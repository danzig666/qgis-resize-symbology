"""QGIS entry point and non-destructive symbol preview."""

import os

from qgis.PyQt.QtCore import QSize, Qt, QTimer
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

try:
    from qgis.PyQt.QtGui import QAction
except ImportError:
    from qgis.PyQt.QtWidgets import QAction

from qgis.core import (
    QgsExpressionContextUtils,
    QgsLayerTreeGroup,
    QgsPalLayerSettings,
    QgsProject,
    QgsRenderContext,
    QgsSymbolLayerUtils,
    QgsUnitTypes,
    QgsVectorLayer,
)

from qgis.gui import QgsMapTool, QgsMapToolPan

from .scaling import resized
from .labels import resized_labels
from .canvas_preview import CanvasPreview

TITLE = "Resize Symbology"
ICON = os.path.join(os.path.dirname(__file__), "icon.svg")
CENTER = getattr(Qt, "AlignmentFlag", Qt).AlignCenter


def targets(tree, project):
    nodes = tree.selectedNodes()
    if not nodes and isinstance(tree.currentNode(), QgsLayerTreeGroup):
        nodes = [tree.currentNode()]
    if nodes:
        candidates = [
            child.layer()
            for node in nodes
            for child in (node.findLayers() if isinstance(node, QgsLayerTreeGroup) else [node])
        ]
        scope = "Selection"
    else:
        candidates = list(project.mapLayers().values())
        scope = "Entire project"
    layers = {
        l.id(): l
        for l in candidates
        if isinstance(l, QgsVectorLayer) and l.isSpatial() and l.renderer() is not None
    }
    return scope, list(layers.values())


def has_labels(layer):
    return layer.labelsEnabled() and layer.labeling() is not None


def apply_scale(layers, factor, include_labels=True):
    # Stage every change first. A failed conversion must never leave half a
    # selection resized. Retain the originals until all replacements succeed.
    changes = []
    for layer in layers:
        try:
            renderer = layer.renderer()
            labels = layer.labeling() if include_labels and has_labels(layer) else None
            changes.append(
                (
                    layer,
                    renderer.clone(),
                    resized(renderer, factor),
                    labels.clone() if labels else None,
                    resized_labels(labels, factor) if labels else None,
                )
            )
        except Exception as exc:
            raise ValueError("{} — {}".format(layer.name(), exc)) from exc

    applied = []
    try:
        for layer, old, new, old_labels, new_labels in changes:
            applied.append((layer, old, old_labels))
            layer.setRenderer(new)
            if new_labels is not None:
                layer.setLabeling(new_labels)
            layer.triggerRepaint()
    except Exception:
        for layer, old, old_labels in reversed(applied):
            layer.setRenderer(old)
            if old_labels is not None:
                layer.setLabeling(old_labels)
            layer.triggerRepaint()
        raise


class ResizeDialog(QDialog):
    def __init__(self, parent, layers, scope, canvas):
        super().__init__(parent)
        self.layers = layers
        self.canvas = canvas
        self.map_preview = CanvasPreview(canvas, layers)
        self.setWindowTitle(TITLE)
        self.setWindowIcon(QIcon(ICON))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)
        count = len(layers)
        heading = QLabel(
            "<b>{}</b> · {} vector layer{}".format(scope, count, "" if count == 1 else "s")
        )
        heading.setToolTip("\n".join(l.name() for l in layers))
        layout.addWidget(heading)

        row = QHBoxLayout()
        layout.addLayout(row)
        row.addWidget(QLabel("Scale"))
        self.percent = QDoubleSpinBox()
        self.percent.setDecimals(3)
        self.percent.setRange(0.001, 10000)
        self.percent.setSingleStep(5)
        self.percent.setSuffix(" %")
        self.percent.setValue(100)
        row.addWidget(self.percent)
        row.addStretch()
        for value in (50, 100, 150, 200):
            button = QPushButton(str(value) + "%")
            button.setAutoDefault(False)
            button.clicked.connect(lambda checked=False, v=value: self.percent.setValue(v))
            row.addWidget(button)

        labeled = sum(has_labels(l) for l in layers)
        self.include_labels = QCheckBox("Scale labels and placement too")
        self.include_labels.setChecked(bool(labeled))
        self.include_labels.setVisible(bool(labeled))
        self.include_labels.setToolTip(
            "Applies to layers with labeling enabled. Pinned coordinates stay fixed."
        )
        layout.addWidget(self.include_labels)
        self.live = QCheckBox("Preview on map")
        self.live.setChecked(True)
        self.live.setToolTip(
            "Show visible layers together. Uncheck to compare with the original map."
        )
        layout.addWidget(self.live)
        self.map_notice = QLabel()
        self.map_notice.setWordWrap(True)
        self.map_notice.setMaximumWidth(470)
        self.map_notice.setTextFormat(getattr(Qt, "TextFormat", Qt).PlainText)
        self.map_notice.hide()
        layout.addWidget(self.map_notice)
        layout.addWidget(QLabel("Preview layer and style"))
        self.layer_box = QComboBox()
        self.layer_box.addItems([l.name() for l in layers])
        layout.addWidget(self.layer_box)
        self.symbol_box = QComboBox()
        for box in (self.layer_box, self.symbol_box):
            box.setMinimumContentsLength(32)
            policy = getattr(QComboBox, "SizeAdjustPolicy", QComboBox)
            box.setSizeAdjustPolicy(policy.AdjustToMinimumContentsLengthWithIcon)
        layout.addWidget(self.symbol_box)
        row = QHBoxLayout()
        layout.addLayout(row)
        self.cards = []
        for title in ("Original", "Resized"):
            stack = QVBoxLayout()
            row.addLayout(stack)
            caption = QLabel(title)
            caption.setAlignment(CENTER)
            stack.addWidget(caption)
            card = QLabel()
            card.setAlignment(CENTER)
            card.setStyleSheet("background: #f5f6f7; border: 1px solid #b5bdc4; color: #344554;")
            card.setFixedSize(232, 150)
            stack.addWidget(card)
            self.cards.append(card)
        self.note = QLabel()
        self.note.setTextFormat(getattr(Qt, "TextFormat", Qt).PlainText)
        self.note.setWordWrap(True)
        self.note.setMaximumWidth(470)
        self.note.setMinimumHeight(self.note.fontMetrics().lineSpacing() * (5 if labeled else 3))
        layout.addWidget(self.note)
        row = QHBoxLayout()
        layout.addLayout(row)
        row.addStretch()
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        row.addWidget(cancel)
        self.apply_button = QPushButton(
            "Resize {} layer{}".format(count, "" if count == 1 else "s")
        )
        self.apply_button.setDefault(True)
        self.apply_button.clicked.connect(self.commit)
        row.addWidget(self.apply_button)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.preview)
        self.layer_box.currentIndexChanged.connect(self.choose_layer)
        self.symbol_box.currentIndexChanged.connect(self.preview)
        self.percent.valueChanged.connect(self.schedule)
        self.include_labels.toggled.connect(self.preview)
        self.live.toggled.connect(self.preview)
        self.choose_layer()
        self.percent.selectAll()
        self.percent.setFocus()

    def showEvent(self, event):
        super().showEvent(event)
        # Leave the center of the map visible. Keep the dialog movable.
        parent = self.parentWidget()
        if parent and self.canvas.isVisible() and not event.spontaneous():
            frame = parent.frameGeometry()
            self.move(
                max(frame.left(), frame.right() - self.frameGeometry().width() - 16),
                max(frame.top(), frame.center().y() - self.frameGeometry().height() // 2),
            )

    def schedule(self):
        self.apply_button.setEnabled(False)
        self.timer.start(160)

    def choose_layer(self):
        self.symbol_box.blockSignals(True)
        self.symbol_box.clear()
        renderer = self.layers[self.layer_box.currentIndex()].renderer()
        self.symbols = self.legend(renderer)
        self.symbol_box.addItems([name for name, sym in self.symbols])
        layer = self.layers[self.layer_box.currentIndex()]
        self.providers = layer.labeling().subProviders() if has_labels(layer) else []
        for i, provider in enumerate(self.providers):
            settings = layer.labeling().settings(provider)
            self.symbol_box.addItem("Label {} · {}".format(i + 1, settings.fieldName[:55]))
        self.symbol_box.setVisible(self.symbol_box.count() > 1 or bool(self.providers))
        self.symbol_box.blockSignals(False)
        self.preview()

    @staticmethod
    def legend(renderer):
        return [
            (item.label() or "Symbol {}".format(i + 1), item.symbol().clone())
            for i, item in enumerate(renderer.legendSymbolItems())
            if item.symbol() is not None
        ]

    def preview(self):
        self.timer.stop()
        self.apply_button.setEnabled(False)
        layer = self.layers[self.layer_box.currentIndex()]
        factor = self.percent.value() / 100
        try:
            self.update_map(factor)
            scaled = resized(layer.renderer(), factor)
            after = self.legend(scaled)
            index = self.symbol_box.currentIndex()
            if index >= len(self.symbols):
                provider = self.providers[index - len(self.symbols)]
                original = layer.labeling()
                changed = (
                    resized_labels(original, factor)
                    if self.include_labels.isChecked()
                    else original
                )
                for card, labeling in zip(self.cards, (original, changed)):
                    style = labeling.settings(provider)
                    card.setPixmap(
                        QgsPalLayerSettings.labelSettingsPreviewPixmap(
                            style, QSize(228, 146), "Map", 12
                        )
                    )
                before = original.settings(provider)
                after = changed.settings(provider)

                def length(key, unit):
                    start, end = getattr(before, key), getattr(after, key)
                    return f"{start:g} → {end:g} {QgsUnitTypes.encodeUnit(unit)}"

                details = []
                if before.xOffset or before.yOffset:
                    details.append("X " + length("xOffset", before.offsetUnits))
                    details.append("Y " + length("yOffset", before.offsetUnits))
                if before.dist:
                    details.append("Distance " + length("dist", before.distUnits))
                if before.repeatDistance:
                    details.append("Repeat " + length("repeatDistance", before.repeatDistanceUnit))
                self.note.setText(
                    ("Base settings  ·  " + "  ·  ".join(details) + "\n" if details else "")
                    + "Text sample only. QGIS resolves placement and collisions on the map. Pinned coordinates stay fixed."
                )
                self.apply_button.setEnabled(factor != 1)
                return
            for card, symbols in zip(self.cards, (self.symbols, after)):
                if index < 0 or index >= len(symbols):
                    card.setText("No legend symbol")
                    continue
                context = QgsRenderContext.fromMapSettings(self.canvas.mapSettings())
                expressions = layer.createExpressionContext()
                expressions.appendScope(
                    QgsExpressionContextUtils.mapSettingsScope(self.canvas.mapSettings())
                )
                context.setExpressionContext(expressions)
                pixmap = QgsSymbolLayerUtils.symbolPreviewPixmap(
                    symbols[index][1], QSize(228, 146), 12, context
                )
                card.setPixmap(pixmap)
            self.note.setText(
                "Applies to all symbols in the listed layers. "
                + (
                    "Label distances and offsets scale. Pinned coordinates stay fixed."
                    if self.include_labels.isChecked()
                    else "Labels stay unchanged. Feature-dependent styles may differ on the map."
                )
            )
            self.apply_button.setEnabled(factor != 1)
        except Exception as exc:
            self.map_preview.restore()
            self.cards[1].setText("Preview unavailable")
            self.note.setText(str(exc))

    def update_map(self, factor):
        notice = ""
        try:
            if not self.live.isChecked():
                self.map_preview.restore()
            else:
                notice = self.map_preview.update(factor, self.include_labels.isChecked())
        except Exception as exc:
            self.map_preview.restore()
            notice = "Map preview unavailable. " + str(exc)
        self.map_notice.setText(notice)
        self.map_notice.setVisible(bool(notice))

    def cleanup(self):
        self.timer.stop()
        self.map_preview.restore()

    def done(self, result):
        self.cleanup()
        super().done(result)

    def commit(self):
        self.cleanup()
        try:
            apply_scale(self.layers, self.percent.value() / 100, self.include_labels.isChecked())
        except Exception as exc:
            QMessageBox.warning(self, TITLE, str(exc))
            return
        self.accept()


class ResizeSymbology:
    def __init__(self, iface):
        self.iface = iface

    def initGui(self):
        self.dialog = None
        self.pan = None
        self.previous_tool = None
        self.action = QAction(QIcon(ICON), TITLE, self.iface.mainWindow())
        self.action.triggered.connect(self.run)
        self.iface.addPluginToMenu(TITLE, self.action)
        self.iface.addToolBarIcon(self.action)

    def unload(self):
        if self.dialog is not None:
            self.dialog.reject()
        self.iface.removePluginMenu(TITLE, self.action)
        self.iface.removeToolBarIcon(self.action)
        self.action.deleteLater()

    def run(self):
        if self.dialog is not None:
            self.dialog.showNormal()
            self.dialog.raise_()
            self.dialog.activateWindow()
            return
        parent = self.iface.mainWindow()
        project = QgsProject.instance()
        scope, layers = targets(self.iface.layerTreeView(), project)
        if not layers:
            QMessageBox.information(
                parent, TITLE, "Select a spatial vector layer or a group containing one."
            )
            return
        canvas = self.iface.mapCanvas()
        dialog = ResizeDialog(parent, layers, scope, canvas)
        self.dialog = dialog
        # Keep a strong reference until finished. exec() blocks the canvas.
        dialog.finished.connect(self.finished)
        project.layerWillBeRemoved.connect(self.layer_removing)
        canvas.layersChanged.connect(self.layers_changed)
        canvas.scaleChanged.connect(self.scale_changed)
        canvas.keyPressed.connect(self.canvas_key)
        self.previous_tool = canvas.mapTool()
        # Leave an active edit tool alone so unfinished digitizing is safe.
        edit_flag = getattr(QgsMapTool, "Flag", QgsMapTool).EditTool
        if not self.previous_tool or not (self.previous_tool.flags() & edit_flag):
            self.pan = QgsMapToolPan(canvas)
            canvas.setMapTool(self.pan)
        dialog.show()

    def layer_removing(self, layer_id):
        if self.dialog and layer_id in self.dialog.map_preview.targets:
            self.dialog.reject()

    def layers_changed(self):
        dialog = self.dialog
        if dialog and not dialog.map_preview.switching:
            dialog.map_preview.current = None
            dialog.schedule()

    def scale_changed(self, scale):
        # QGIS redraws the map while navigating. Refresh the sample cards
        # for map-unit sizes and scale-dependent expressions after zooming.
        if self.dialog and not self.dialog.map_preview.switching:
            self.dialog.timer.start(160)

    def canvas_key(self, event):
        if self.dialog and self.pan and self.dialog.canvas.mapTool() == self.pan:
            if event.key() == getattr(Qt, "Key", Qt).Key_Escape:
                self.dialog.reject()

    def finished(self, accepted):
        dialog = self.dialog
        self.dialog = None
        project = QgsProject.instance()
        canvas = dialog.canvas
        project.layerWillBeRemoved.disconnect(self.layer_removing)
        canvas.layersChanged.disconnect(self.layers_changed)
        canvas.scaleChanged.disconnect(self.scale_changed)
        canvas.keyPressed.disconnect(self.canvas_key)
        dialog.deleteLater()
        if self.pan is not None:
            if canvas.mapTool() == self.pan:
                try:
                    if self.previous_tool is not None:
                        canvas.setMapTool(self.previous_tool)
                    else:
                        canvas.unsetMapTool(self.pan)
                except RuntimeError:
                    # The previous tool's plugin may have been unloaded.
                    canvas.unsetMapTool(self.pan)
            self.pan.deleteLater()
        self.pan = self.previous_tool = None
        if accepted:
            project.setDirty(True)
            for layer in dialog.layers:
                self.iface.layerTreeView().refreshLayerSymbology(layer.id())
            canvas.refresh()
            self.iface.messageBar().pushSuccess(
                TITLE,
                "Resized {} layer(s) to {:g}%.".format(len(dialog.layers), dialog.percent.value()),
            )

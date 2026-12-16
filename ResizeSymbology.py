"""QGIS entry point and non-destructive symbol preview."""

import os

from qgis.PyQt.QtCore import QSize, Qt, QTimer
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import (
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
    QgsProject,
    QgsRenderContext,
    QgsSymbolLayerUtils,
    QgsVectorLayer,
)

from .scaling import resized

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


def apply_scale(layers, factor):
    # Stage every change first. A failed conversion must never leave half a
    # selection resized. Retain the originals until all replacements succeed.
    changes = []
    for layer in layers:
        try:
            renderer = layer.renderer()
            changes.append((layer, renderer.clone(), resized(renderer, factor)))
        except Exception as exc:
            raise ValueError("{} — {}".format(layer.name(), exc)) from exc

    applied = []
    try:
        for layer, old, new in changes:
            applied.append((layer, old))
            layer.setRenderer(new)
            layer.triggerRepaint()
    except Exception:
        for layer, old in reversed(applied):
            layer.setRenderer(old)
            layer.triggerRepaint()
        raise


class ResizeDialog(QDialog):
    def __init__(self, parent, layers, scope, canvas):
        super().__init__(parent)
        self.layers = layers
        self.canvas = canvas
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

        layout.addWidget(QLabel("Preview layer and symbol"))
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
        self.choose_layer()
        self.percent.selectAll()
        self.percent.setFocus()

    def schedule(self):
        self.apply_button.setEnabled(False)
        self.timer.start(160)

    def choose_layer(self):
        self.symbol_box.blockSignals(True)
        self.symbol_box.clear()
        renderer = self.layers[self.layer_box.currentIndex()].renderer()
        self.symbols = self.legend(renderer)
        self.symbol_box.addItems([name for name, sym in self.symbols])
        self.symbol_box.setVisible(len(self.symbols) > 1)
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
            scaled = resized(layer.renderer(), factor)
            after = self.legend(scaled)
            index = self.symbol_box.currentIndex()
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
                "Applies to all symbols in the listed layers. Legend samples may differ from feature-dependent styles. Labels stay unchanged."
            )
            self.apply_button.setEnabled(factor != 1)
        except Exception as exc:
            self.cards[1].setText("Preview unavailable")
            self.note.setText(str(exc))

    def commit(self):
        try:
            apply_scale(self.layers, self.percent.value() / 100)
        except Exception as exc:
            QMessageBox.warning(self, TITLE, str(exc))
            return
        self.accept()


class ResizeSymbology:
    def __init__(self, iface):
        self.iface = iface

    def initGui(self):
        self.action = QAction(QIcon(ICON), TITLE, self.iface.mainWindow())
        self.action.triggered.connect(self.run)
        self.iface.addPluginToMenu(TITLE, self.action)
        self.iface.addToolBarIcon(self.action)

    def unload(self):
        self.iface.removePluginMenu(TITLE, self.action)
        self.iface.removeToolBarIcon(self.action)
        self.action.deleteLater()

    def run(self):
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
        execute = getattr(dialog, "exec", None) or dialog.exec_
        if execute():
            project.setDirty(True)
            for layer in layers:
                self.iface.layerTreeView().refreshLayerSymbology(layer.id())
            canvas.refresh()
            self.iface.messageBar().pushSuccess(
                TITLE, "Resized {} layer(s) to {:g}%.".format(len(layers), dialog.percent.value())
            )
        dialog.deleteLater()

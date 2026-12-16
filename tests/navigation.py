"""Run the plugin entry point with a real QGIS canvas and Qt input events."""

from fixture import *
from qgis.PyQt.QtCore import QPoint, QPointF
from qgis.PyQt.QtGui import QWheelEvent
from qgis.PyQt.QtTest import QTest
from qgis.PyQt.QtWidgets import QMainWindow
from qgis.gui import QgsMapToolZoom

project = QgsProject.instance()
a, b = [QgsVectorLayer("Point?crs=EPSG:3857", n, "memory") for n in ("A", "B")]
project.addMapLayers([a, b])
a.renderer().symbol().setSize(4)
label = QgsPalLayerSettings()
label.fieldName = "'Town'"
label.isExpression = True
a.setLabeling(QgsVectorLayerSimpleLabeling(label))
a.setLabelsEnabled(True)
ft = QgsFeature()
ft.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(0, 0)))
a.dataProvider().addFeatures([ft])
a.updateExtents()


class Interface(QMainWindow):
    selected = a

    def mainWindow(self):
        return self

    def layerTreeView(self):
        return self

    def selectedNodes(self):
        return [project.layerTreeRoot().findLayer(self.selected.id())]

    def mapCanvas(self):
        return canvas

    def addPluginToMenu(self, *args):
        pass

    def addToolBarIcon(self, *args):
        pass

    def removePluginMenu(self, *args):
        pass

    def removeToolBarIcon(self, *args):
        pass

    def messageBar(self):
        return self

    def pushSuccess(self, *args):
        pass

    def refreshLayerSymbology(self, key):
        assert key == a.id()


window = Interface()
window.setCentralWidget(canvas)
window.resize(1200, 650)
window.show()
canvas.setDestinationCrs(a.crs())
canvas.setLayers([a, b])
canvas.setExtent(QgsRectangle(-600, -325, 600, 325))
old = QgsMapToolZoom(canvas, False)
canvas.setMapTool(old)
QTest.qWait(120)
plugin = pkg.classFactory(window)
plugin.initGui()
plugin.run()
d = plugin.dialog
assert d.isVisible() and not d.isModal() and canvas.isEnabled()
assert isinstance(canvas.mapTool(), QgsMapToolPan)
plugin.run()
assert d is plugin.dialog
d.percent.setValue(150)
QTest.qWait(300)
assert canvas.layers()[0].renderer().symbol().size() == 6, d.map_notice.text()
window.selected = b
viewport = canvas.viewport()
mouse = getattr(Qt, "MouseButton", Qt)
mod = getattr(Qt, "KeyboardModifier", Qt).NoModifier
before = canvas.center()
start = QPoint(240, 280)
end = QPoint(340, 320)
QTest.mousePress(viewport, mouse.LeftButton, mod, start)
QTest.mouseMove(viewport, end, 50)
QTest.mouseRelease(viewport, mouse.LeftButton, mod, end)
QTest.qWait(200)
assert canvas.center() != before, (canvas.center(), before)
scale = canvas.scale()
coords = (QPointF(start), QPointF(viewport.mapToGlobal(start)), QPoint(), QPoint(0, 120))
try:
    wheel = QWheelEvent(
        *coords, mouse.NoButton, mod, getattr(Qt, "ScrollPhase", Qt).NoScrollPhase, False
    )
except TypeError:  # Qt 5.11
    wheel = QWheelEvent(*coords, 120, Qt.Vertical, mouse.NoButton, mod)
app.sendEvent(viewport, wheel)
QTest.qWait(300)
assert canvas.scale() < scale
view = canvas.extent()
assert canvas.layers()[0].renderer().symbol().size() == 6
assert canvas.layers()[1] == b
QTest.keyClick(canvas, getattr(Qt, "Key", Qt).Key_Escape)
assert plugin.dialog is None
assert canvas.layers() == [a, b] and canvas.extent() == view and canvas.mapTool() == old
assert a.renderer().symbol().size() == 4

window.selected = a
plugin.run()
d = plugin.dialog
d.percent.setValue(200)
d.preview()
canvas.setLayers([b, a])
QTest.qWait(300)
assert canvas.layers()[0] == b and canvas.layers()[1].renderer().symbol().size() == 8
canvas.setMapTool(old)
d.commit()
assert plugin.dialog is None and canvas.mapTool() == old
assert canvas.layers() == [b, a] and a.renderer().symbol().size() == 8
plugin.run()
plugin.dialog.percent.setValue(150)
plugin.dialog.preview()
project.removeMapLayer(a.id())
assert plugin.dialog is None
window.selected = b
plugin.run()
plugin.unload()
assert plugin.dialog is None and canvas.mapTool() == old
print(Qgis.QGIS_VERSION, "pan, wheel zoom, cancel, resize, removal and unload passed")
canvas.unsetMapTool(old)
canvas.setLayers([])
QTest.qWait(250)
canvas.waitWhileRendering()
window.close()
window.takeCentralWidget()
window.deleteLater()
QTest.qWait(100)

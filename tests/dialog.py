import importlib.util
import os, sys
from qgis.core import *
from qgis.gui import QgsMapCanvas
from qgis.PyQt.QtCore import QSize
from qgis.PyQt.QtGui import QIcon

app = QgsApplication([], True)
app.initQgis()
from qgis.PyQt.QtGui import QFontDatabase, QFont

QFontDatabase.addApplicationFont("C:/Windows/Fonts/segoeui.ttf")
app.setFont(QFont("Segoe UI", 10))
spec = importlib.util.spec_from_file_location("ResizeSymbology", os.path.abspath("__init__.py"))
pkg = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = pkg
spec.loader.exec_module(pkg)
from ResizeSymbology.ResizeSymbology import *

canvas = QgsMapCanvas()
layers = [QgsVectorLayer(t, t, "memory") for t in ("Point", "LineString", "Polygon")]
layers[0].renderer().symbol().setSize(9)
project = QgsProject.instance()
group = project.layerTreeRoot().addGroup("Test")
for l in layers:
    project.addMapLayer(l, False)
    group.addLayer(l)


class Tree:
    def selectedNodes(self):
        return [group, group.findLayers()[0]]

    def currentNode(self):
        return group


assert targets(Tree(), project) == ("Selection", layers)
d = ResizeDialog(None, layers, "Selection", canvas)
d.show()
assert not d.apply_button.isEnabled()
for n in [2, 1, 0]:
    d.layer_box.setCurrentIndex(n)
    d.percent.setValue(150)
    d.preview()
    assert d.apply_button.isEnabled(), d.note.text()
d.reject()
assert layers[0].renderer().symbol().size() == 9
d = ResizeDialog(None, layers, "Selection", canvas)
d.show()
d.percent.setValue(200)
d.preview()
app.processEvents()
print(d.note.text(), d.apply_button.isEnabled(), flush=True)
if len(sys.argv) > 1:
    d.grab().save(sys.argv[1])
assert d.apply_button.isEnabled()
assert d.cards[0].pixmap().toImage() != d.cards[1].pixmap().toImage()
assert not QIcon(ICON).pixmap(QSize(32, 32)).isNull()
d.commit()
assert layers[0].renderer().symbol().size() == 18


class Broken:
    def renderer(self):
        raise RuntimeError("Simulated renderer failure")

    def name(self):
        return "Bad layer"


try:
    apply_scale([layers[0], Broken()], 2)
    raise AssertionError("Expected failed staging")
except ValueError:
    assert layers[0].renderer().symbol().size() == 18
print("Dialog checks passed", Qgis.QGIS_VERSION)

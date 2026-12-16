"""Exercise live rendering and rollback on a real QgsMapCanvas."""

from fixture import *
from qgis.PyQt.QtTest import QTest

project = QgsProject.instance()


def make_layer(name, x):
    layer = QgsVectorLayer("Point?crs=EPSG:3857&field=name:string", name, "memory")
    project.addMapLayer(layer)
    ft = QgsFeature(layer.fields())
    ft.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(x, 0)))
    ft.setAttributes([name])
    layer.dataProvider().addFeatures([ft])
    layer.updateExtents()
    p = QgsPalLayerSettings()
    p.fieldName = "name"
    p.dist = 4
    fmt = p.format()
    fmt.setSize(10)
    p.setFormat(fmt)
    layer.setLabeling(QgsVectorLayerSimpleLabeling(p))
    layer.setLabelsEnabled(True)
    layer.renderer().symbol().setSize(6)
    return layer


a = make_layer("Town", -160)
b = make_layer("Lake", 0)
c = make_layer("Hill", 160)
original = [a, b, c]
canvas.setCachingEnabled(True)
canvas.resize(700, 400)
canvas.setDestinationCrs(a.crs())
canvas.setLayers(original)
canvas.setExtent(QgsRectangle(-350, -200, 350, 200))
canvas.show()
canvas.refresh()


def image():
    QTest.qWait(240)
    canvas.waitWhileRendering()
    app.processEvents()
    return canvas.grab().toImage()


def snapshot(layer):
    m = QgsMapLayerStyle()
    m.readFromLayer(layer)
    return m.xmlData()


base = image()
extent = canvas.extent()
styles = [snapshot(l) for l in original]


def check_original(dirty):
    assert canvas.layers() == original
    assert canvas.extent() == extent
    assert [snapshot(l) for l in original] == styles
    assert project.isDirty() == dirty
    assert image() == base


for i in range(3):
    dirty = i == 1
    project.setDirty(dirty)
    d = ResizeDialog(None, [a, c], "Selection", canvas)
    d.show()
    d.percent.setValue(200)
    changed = image()
    assert changed != base, d.map_notice.text()
    assert not d.map_notice.text(), d.map_notice.text()
    first, middle, last = canvas.layers()
    assert middle == b and first != a and last != c
    assert first.renderer().symbol().size() == 12
    assert last.labeling().settings().format().size() == 20
    assert a.renderer().symbol().size() == 6 and c.labeling().settings().format().size() == 10
    assert project.isDirty() == dirty
    d.include_labels.setChecked(False)
    assert image() != changed
    assert last.labeling().settings().format().size() == 10
    d.live.setChecked(False)
    check_original(dirty)
    d.include_labels.setChecked(True)
    d.live.setChecked(True)
    assert image() == changed
    d.percent.setValue(150)
    d.preview()
    assert canvas.layers()[0].renderer().symbol().size() == 9
    d.percent.setValue(75)
    if i == 0:
        d.reject()
    if i == 1:
        d.close()
    if i == 2:
        QTest.keyClick(d, getattr(Qt, "Key", Qt).Key_Escape)
    check_original(dirty)

# Cancel during a burst, before the next timer fires.
d = ResizeDialog(None, [a, c], "Selection", canvas)
d.show()
for scale in (50, 200, 125, 100, 150):
    d.percent.setValue(scale)
    d.preview()
    if scale == 100:
        assert canvas.layers() == original
    else:
        assert abs(canvas.layers()[0].renderer().symbol().size() - scale * 0.06) < 1e-6
d.reject()
check_original(False)

# Pending edits are never replaced with an outdated provider snapshot.
assert a.startEditing()
fid = next(a.getFeatures()).id()
assert a.changeAttributeValue(fid, 0, "Unsaved")
d = ResizeDialog(None, [a, c], "Selection", canvas)
d.show()
d.percent.setValue(200)
d.preview()
assert canvas.layers()[0] == a and canvas.layers()[2] != c
assert a.name() in d.map_notice.text()
d.reject()
assert a.isModified() and a.getFeature(fid)[0] == "Unsaved"
assert a.rollBack()
check_original(project.isDirty())

d = ResizeDialog(None, [a, c], "Selection", canvas)
d.show()
d.percent.setValue(200)
assert image() == changed
d.commit()
assert canvas.layers() == original
assert image() == changed
assert a.renderer().symbol().size() == 12 and c.labeling().settings().format().size() == 20
print(Qgis.QGIS_VERSION, "canvas checks passed")

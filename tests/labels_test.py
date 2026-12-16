from fixture import *
from ResizeSymbology.labels import resized_labels

p = QgsPalLayerSettings()
p.fieldName = "name"
p.xOffset = -3.5
p.yOffset = 2
p.dist = 4
p.repeatDistance = 15
p.angleOffset = 23
fmt = p.format()
fmt.setSize(10)
fmt.setLineHeight(1.25)
buf = fmt.buffer()
buf.setEnabled(True)
buf.setSize(0.75)
fmt.setBuffer(buf)
p.setFormat(fmt)
c = QgsSimpleLineCallout()
c.setEnabled(True)
c.setOffsetFromAnchor(2)
c.setOffsetFromLabel(1)
c.setMinimumLength(4)
c.lineSymbol().setWidth(0.5)
p.setCallout(c)
dd = p.dataDefinedProperties()
for k, x in [(0, "@value+2"), (78, "array(-2,3)"), (9, "35"), (10, "48"), (111, "0.34")]:
    if k in p.propertyDefinitions():
        dd.setProperty(k, QgsProperty.fromExpression(x))
simple = QgsVectorLayerSimpleLabeling(p)
root = QgsRuleBasedLabeling.Rule(None)
root.appendChild(QgsRuleBasedLabeling.Rule(QgsPalLayerSettings(p)))
rules = QgsRuleBasedLabeling(root)
for obj in (simple, rules):
    rr = resized_labels(obj, 2)
    a = rr.settings(rr.subProviders()[0])
    assert (a.xOffset, a.yOffset, a.dist, a.repeatDistance, a.angleOffset) == (-7, 4, 8, 30, 23)
    assert a.format().size() == 20
    assert a.format().lineHeight() == 1.25
    assert a.format().buffer().size() == 1.5
    assert a.callout().offsetFromAnchor() == 4 and a.callout().offsetFromLabel() == 2
    assert a.callout().minimumLength() == 8 and a.callout().lineSymbol().width() == 1
    ctx = QgsExpressionContext()
    ctx.appendScope(QgsExpressionContextScope())
    ctx.setOriginalValueVariable(20)
    for k, v in [(0, 24), (78, "-4,6"), (9, 35), (10, 48), (111, 0.34)]:
        if k not in p.propertyDefinitions():
            continue
        e = QgsExpression(a.dataDefinedProperties().property(k).asExpression())
        value = e.evaluate(ctx)
        assert v == value, (k, value, e.expression(), e.evalErrorString())
layer = QgsVectorLayer("Point?crs=EPSG:3857&field=name:string", "Places", "memory")
layer.setLabeling(simple)
layer.setLabelsEnabled(True)
d = ResizeDialog(None, [layer], "Selection", canvas)
d.show()
d.symbol_box.setCurrentIndex(1)
d.percent.setValue(150)
d.preview()
assert d.apply_button.isEnabled(), d.note.text()
app.processEvents()
if len(sys.argv) > 1:
    d.grab().save(sys.argv[1])
d.commit()
assert layer.labelsEnabled() and layer.labeling().settings().format().size() == 15
apply_scale([layer], 2, False)
assert layer.labeling().settings().format().size() == 15


def measure(layer):
    ms = QgsMapSettings()
    ms.setDestinationCrs(layer.crs())
    ms.setLayers([layer])
    ms.setExtent(QgsRectangle(0, 0, 800, 600))
    ms.setOutputSize(QSize(800, 600))
    ms.setOutputDpi(96)
    job = QgsMapRendererParallelJob(ms)
    job.start()
    job.waitForFinished()
    result = job.takeLabelingResults()
    found = result.labelsWithinRect(ms.extent())
    assert len(found) == 1, len(found)
    r = found[0].labelRect
    return (r.center().x() - 400, r.center().y() - 300, r.width(), r.height())


point = QgsFeature(layer.fields())
point.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(400, 300)))
point.setAttributes(["Town"])
assert layer.dataProvider().addFeatures([point])[0]
layer.updateExtents()
style = QgsPalLayerSettings()
style.fieldName = "name"
style.placement = (
    Qgis.LabelPlacement.OverPoint
    if hasattr(Qgis, "LabelPlacement")
    else QgsPalLayerSettings.OverPoint
)
style.xOffset = 9
style.yOffset = -6
f = style.format()
f.setFont(QFont("Segoe UI"))
f.setSize(12)
style.setFormat(f)
layer.setLabeling(QgsVectorLayerSimpleLabeling(style))
base = measure(layer)
print("Baseline", base, flush=True)
for scale in [0.5, 1.5, 2]:
    layer.setLabeling(resized_labels(QgsVectorLayerSimpleLabeling(style), scale))
    dims = measure(layer)
    print("Placement", scale, dims, flush=True)
    # Center displacement is continuous. Hinting rounds individual glyphs to pixels.
    for x, y in zip(base[:2], dims[:2]):
        assert abs(x * scale - y) < 1e-6, (x, y, scale)
    for x, y in zip(base[2:], dims[2:]):
        assert abs(x * scale - y) <= 4, (x, y, scale)

style.xOffset = 0
style.yOffset = 0
for key, expr in [(9, "322"), (10, "221")]:
    style.dataDefinedProperties().setProperty(key, QgsProperty.fromExpression(expr))
for scale in (1, 2):
    layer.setLabeling(resized_labels(QgsVectorLayerSimpleLabeling(style), scale))
    x, y, w, h = measure(layer)
    print("Pinned", scale, x - w / 2, y - h / 2, flush=True)
    assert abs(x - w / 2 + 78) < 1e-6 and abs(y - h / 2 + 79) < 1e-6

# Along a horizontal line the perpendicular gap should scale, while a
# fractional anchor continues to refer to the same point on the feature.
line = QgsVectorLayer("LineString?crs=EPSG:3857&field=name:string", "Roads", "memory")
road = QgsFeature(line.fields())
road.setAttributes(["Road"])
road.setGeometry(QgsGeometry.fromWkt("LINESTRING(50 300,750 300)"))
assert line.dataProvider().addFeatures([road])[0]
line.updateExtents()
style = QgsPalLayerSettings()
style.fieldName = "name"
style.placement = (
    Qgis.LabelPlacement.Line if hasattr(Qgis, "LabelPlacement") else QgsPalLayerSettings.Line
)
style.dist = 5
style.setFormat(f)
if hasattr(style, "lineSettings"):
    line_settings = style.lineSettings()
    line_settings.setOverrunDistance(3)
    if hasattr(line_settings, "setLineAnchorPercent"):
        line_settings.setLineAnchorPercent(0.35)
    style.setLineSettings(line_settings)
base = QgsVectorLayerSimpleLabeling(style)
line.setLabeling(base.clone())
line.setLabelsEnabled(True)
for scale in (1, 2):
    new = resized_labels(base, scale)
    if hasattr(style, "lineSettings"):
        assert new.settings().lineSettings().overrunDistance() == 3 * scale
        if hasattr(line_settings, "lineAnchorPercent"):
            assert new.settings().lineSettings().lineAnchorPercent() == 0.35
    line.setLabeling(new)
    x, y, w, h = measure(line)
    gap = abs(y) - h / 2
    print("Line gap", scale, gap)
    if scale == 1:
        original_gap = gap
    else:
        assert abs(gap - 2 * original_gap) < 1e-6

# Modern versions also support separate tab stops and balloon callouts.
if "QgsBalloonCallout" in globals():
    balloon = QgsBalloonCallout()
    balloon.setMargins(QgsMargins(1, 2, 3, 4))
    balloon.setWedgeWidth(2)
    balloon.setCornerRadius(3)
    style.setCallout(balloon)
    a = resized_labels(QgsVectorLayerSimpleLabeling(style), 2).settings()
    assert a.callout().margins().top() == 4
    assert a.callout().cornerRadius() == 6 and a.callout().wedgeWidth() == 4
if hasattr(f, "setTabPositions"):
    f.setTabStopDistanceUnit(Qgis.RenderUnit.Millimeters)
    f.setTabPositions([QgsTextFormat.Tab(5), QgsTextFormat.Tab(10)])
    f.setLineHeightUnit(Qgis.RenderUnit.Millimeters)
    f.setLineHeight(6)
    style.setFormat(f)
    a = resized_labels(QgsVectorLayerSimpleLabeling(style), 2).settings()
    assert a.format().lineHeight() == 12
    assert [t.position() for t in a.format().tabPositions()] == [10, 20]


if hasattr(style, "thinningSettings") and hasattr(
    style.thinningSettings(), "setLabelMarginDistance"
):
    thinning = style.thinningSettings()
    thinning.setLabelMarginDistance(3)
    thinning.setMinimumDistanceToDuplicate(12)
    style.setThinningSettings(thinning)
    a = resized_labels(QgsVectorLayerSimpleLabeling(style), 1.5).settings()
    assert a.thinningSettings().labelMarginDistance() == 4.5
    assert a.thinningSettings().minimumDistanceToDuplicate() == 18

layer.setLabelsEnabled(False)
disabled_size = layer.labeling().settings().format().size()
apply_scale([layer], 2)
assert not layer.labelsEnabled()
assert layer.labeling().settings().format().size() == disabled_size
print(Qgis.QGIS_VERSION, "All placement checks passed")

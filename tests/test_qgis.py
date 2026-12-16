import os
import sqlite3
import sys
import math
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scaling import resized
from qgis.core import *
from qgis.PyQt.QtXml import QDomDocument
from qgis.PyQt.QtCore import QSize

app = QgsApplication([], True)
app.initQgis()


def walk(s):
    for l in s.symbolLayers():
        yield l
        if l.subSymbol():
            yield from walk(l.subSymbol())


def database(path):
    counts = Counter()
    db = sqlite3.connect("file:" + os.path.abspath(path).replace("\\", "/") + "?mode=ro", uri=True)
    for name, xml in db.execute("select name, xml from symbol"):
        try:
            d = QDomDocument()
            d.setContent(xml)
            s = QgsSymbolLayerUtils.loadSymbol(d.documentElement(), QgsReadWriteContext())
            assert s
            r = QgsSingleSymbolRenderer(s)
            new = resized(r, 2)
            before, after = list(walk(r.symbol())), list(walk(new.symbol()))
            assert len(before) == len(after)
            for a, b in zip(before, after):
                assert a.layerType() == b.layerType()
                counts[a.layerType()] += 1
                p, q = a.properties(), b.properties()
                for key in (
                    "size",
                    "width",
                    "height",
                    "line_width",
                    "interval",
                    "outline_width",
                    "hash_length",
                    "distance",
                    "distance_x",
                    "distance_y",
                    "displacement_x",
                    "displacement_y",
                    "symbol_width",
                    "symbol_height",
                    "arrow_width",
                    "arrow_start_width",
                    "head_length",
                    "head_thickness",
                    "offset",
                    "customdash",
                    "offset_along_line",
                    "offset_x",
                    "offset_y",
                    "density_area",
                    "random_deviation_x",
                    "random_deviation_y",
                    "average_angle_length",
                ):
                    if key not in p:
                        continue
                    if a.layerType() == "RasterFill" and key == "width" and float(p[key]) == 0:
                        assert float(q[key]) == 200
                        continue
                    if p.get(key + "_unit") == "Percentage":
                        continue
                    parts = lambda v: [float(i) for i in str(v).replace(";", ",").split(",")]
                    assert len(parts(p[key])) == len(parts(q[key]))
                    assert all(
                        math.isclose(
                            x * (4 if key == "density_area" else 2),
                            y,
                            abs_tol=1e-8,
                            rel_tol=0.00001,
                        )
                        for x, y in zip(parts(p[key]), parts(q[key]))
                    ), (a.layerType(), key, p[key], q[key])
                for key in (
                    "angle",
                    "color",
                    "line_color",
                    "outline_color",
                    "seed",
                    "point_count",
                    "fixedAspectRatio",
                    "alpha",
                ):
                    if key in p:
                        assert p[key] == q[key], (key, p[key], q[key])
                if a.layerType() == "GeometryGenerator" and "wave(" in str(
                    p.get("geometryModifier")
                ):
                    original = QgsExpression(p["geometryModifier"])
                    changed = QgsExpression(q["geometryModifier"])
                    if not original.hasParserError():
                        assert not changed.hasParserError() and original.dump() != changed.dump()
            if "--render" in sys.argv:
                for renderer in (r, new):
                    pixmap = QgsSymbolLayerUtils.symbolPreviewPixmap(
                        renderer.symbol(), QSize(228, 146), 12
                    )
                    assert not pixmap.isNull()
            counts["symbols"] += 1
        except Exception as exc:
            counts["failed"] += 1
            if counts["failed"] < 12:
                print(name, repr(exc), flush=True)
    print(Qgis.QGIS_VERSION, counts)
    db.close()
    assert counts["symbols"] and not counts["failed"]


def checks():
    # Keep renderer objects alive while inspecting their C++-owned symbols.
    for factor in [0, -1, float("nan"), float("inf")]:
        try:
            resized(None, factor)
            raise AssertionError("invalid factor accepted")
        except ValueError:
            pass
    marker = QgsMarkerSymbol.createSimple({"size": "8", "offset": "1,-3", "outline_width": "0.4"})
    layer = marker.symbolLayer(0)
    props = layer.dataDefinedProperties()
    props.setProperty(0, QgsProperty.fromExpression("2 + @value"))
    props.setProperty(7, QgsProperty.fromExpression("array(-3,4)"))
    layer.setPaintEffect(QgsDropShadowEffect())
    limits = QgsMapUnitScale(100, 200)
    limits.minSizeMM = 1
    limits.minSizeMMEnabled = True
    layer.setSizeMapUnitScale(limits)
    if hasattr(marker, "setBufferSettings"):
        buf = QgsSymbolBufferSettings()
        buf.setEnabled(True)
        buf.setSize(2)
        marker.setBufferSettings(buf)
    r = QgsSingleSymbolRenderer(marker)
    rr = resized(r, 0.5)
    assert r.symbol().size() == 8
    if hasattr(marker, "setBufferSettings"):
        assert rr.symbol().bufferSettings().size() == 1
    a = rr.symbol().symbolLayer(0)
    assert a.sizeMapUnitScale().minSizeMM == 0.5
    assert a.sizeMapUnitScale().minScale == 100
    assert a.paintEffect().offsetDistance() == layer.paintEffect().offsetDistance() / 2
    ctx = QgsExpressionContext()
    ctx.appendScope(QgsExpressionContextScope())
    ctx.setOriginalValueVariable(4)
    for k, expected in [(0, 5), (7, "-1.5,2")]:
        e = QgsExpression(a.dataDefinedProperties().property(k).asExpression())
        v = e.evaluate(ctx)
        assert v == expected, (v, e.evalErrorString(), e.expression())
    prop = QgsProperty.fromField("radius")
    prop.setTransformer(QgsSizeScaleTransformer())
    props.setProperty(0, prop)
    rr = resized(r, 2)
    result = rr.symbol().symbolLayer(0).dataDefinedProperties().property(0).toVariant()
    assert result["field"] == "radius" and result["transformer"]["d"]["maxSize"] == 2
    line = QgsLineSymbol.createSimple(
        {
            "line_width": "2",
            "trim_distance_start": "12",
            "trim_distance_start_unit": "Percentage",
            "dash_pattern_offset": "1",
        }
    )
    rule = QgsRuleBasedRenderer(line)
    rule.rootRule().children()[0].setFilterExpression('"abc" = 2')
    new = resized(rule, 3)
    child = new.rootRule().children()[0]
    assert child.filterExpression() == '"abc" = 2'
    assert child.symbol().width() == 6
    p = child.symbol().symbolLayer(0).properties()
    if "trim_distance_start" in p:
        assert float(p["trim_distance_start"]) == 12
    if "dash_pattern_offset" in p:
        assert float(p["dash_pattern_offset"]) == 3
    cats = QgsCategorizedSymbolRenderer(
        "code",
        [
            QgsRendererCategory(i, QgsMarkerSymbol.createSimple({"size": str(i)}), str(i))
            for i in [3, 4]
        ],
    )
    rr = resized(cats, 1.5)
    assert [c.symbol().size() for c in rr.categories()] == [4.5, 6]
    heat = QgsHeatmapRenderer()
    if hasattr(heat, "dataDefinedProperties"):
        heat.dataDefinedProperties().setProperty(0, QgsProperty.fromExpression("5"))
        rr = resized(heat, 3)
        assert rr.radius() == heat.radius() * 3
        assert (
            QgsExpression(rr.dataDefinedProperties().property(0).asExpression()).evaluate(ctx) == 15
        )
    print("Renderer checks passed", flush=True)


if __name__ == "__main__":
    checks()
    database(sys.argv[1])

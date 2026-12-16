"""Scale distances in a QGIS renderer, leaving the layer and its other styles alone."""

import math
import re

from qgis.PyQt.QtXml import QDomDocument
from qgis.core import (
    QgsExpression,
    QgsExpressionNodeFunction,
    QgsFeatureRenderer,
    QgsProperty,
    QgsReadWriteContext,
    QgsXmlUtils,
)

# Serialized by the individual QgsSymbolLayer subclasses. Never walk arbitrary
# Option values (ramp stops, colors, expression inputs and flags are numbers too).
LENGTHS = set(
    """
    size symbol_width symbol_height outline_width line_width width height
    offset offset_x offset_y offset_along_line interval average_angle_length
    trim_distance_start trim_distance_end customdash dash_pattern_offset
    hash_length arrow_width arrow_start_width head_length head_thickness
    width_varying_minimum_width width_varying_maximum_width
    distance distance_x distance_y displacement_x displacement_y
    random_deviation_x random_deviation_y max_distance blur_radius label_offset
""".split()
)
EFFECTS = set("blur_level spread offset_distance translate_x translate_y".split())
DYNAMIC = {
    "size": "size",
    "outlineWidth": "outline_width",
    "width": "width",
    "height": "height",
    "offset": "offset",
    "lineDistance": "distance",
    "blurRadius": "blur_radius",
    "shapeburstMaxDist": "max_distance",
    "distanceX": "distance_x",
    "distanceY": "distance_y",
    "displacementX": "displacement_x",
    "displacementY": "displacement_y",
    "customDash": "customdash",
    "interval": "interval",
    "offsetAlongLine": "offset_along_line",
    "averageAngleLength": "average_angle_length",
    "arrowWidth": "arrow_width",
    "arrowStartWidth": "arrow_start_width",
    "arrowHeadLength": "head_length",
    "arrowHeadThickness": "head_thickness",
    "offsetX": "offset_x",
    "offsetY": "offset_y",
    "densityArea": "density_area",
    "dashPatternOffset": "dash_pattern_offset",
    "trimStart": "trim_distance_start",
    "trimEnd": "trim_distance_end",
    "randomOffsetX": "random_deviation_x",
    "randomOffsetY": "random_deviation_y",
    "extent_buffer": "extent_buffer",
    "heatmapRadius": "radius",
}
ATTRIBUTES = {
    "symbol": ("extent_buffer",),
    "buffer": ("size",),
    "renderer-v2": ("radius", "circleWidth", "circleRadiusAddition", "tolerance"),
}
TEXT_LENGTHS = {
    "placement": (
        "dist",
        "xOffset",
        "yOffset",
        "repeatDistance",
        "maximumDistance",
        "overrunDistance",
        "labelMarginDistance",
        "minDistanceToDuplicates",
    ),
    "rendering": ("fontMinPixelSize", "fontMaxPixelSize"),
    "text-style": (
        "fontSize",
        "fontLetterSpacing",
        "fontWordSpacing",
        "tabStopDistance",
        "multilineHeight",
    ),
    "text-buffer": ("bufferSize",),
    "text-mask": ("maskSize", "maskSize2"),
    "background": (
        "shapeSizeX",
        "shapeSizeY",
        "shapeOffsetX",
        "shapeOffsetY",
        "shapeRadiiX",
        "shapeRadiiY",
        "shapeBorderWidth",
    ),
    "shadow": ("shadowOffsetDist", "shadowRadius"),
}


def number(n):
    if not math.isfinite(n):
        raise ValueError("Non-finite symbol dimension")
    return format(n, ".15g")


def multiply(value, factor):
    return "".join(
        part if part in (",", ";") else number(float(part) * factor)
        for part in re.split("([,;])", value)
    )


def elements(parent, tag=""):
    child = parent.firstChildElement(tag)
    while not child.isNull():
        following = child.nextSiblingElement(tag)
        yield child
        child = following


def wave_expression(source, factor):
    # QGIS resolves named arguments into function order, including optional
    # arguments. Touch only the wavelength/amplitude slots of a root wave.
    expr = QgsExpression(source)
    node = expr.rootNode()
    if not isinstance(node, QgsExpressionNodeFunction):
        return source
    name = node.dump().partition("(")[0].lower()
    if not re.fullmatch(r"(?:triangular_|square_)?wave(?:_randomized)?", name):
        return source
    args = [arg.dump() for arg in node.args().list()]
    for i in range(1, 5 if name.endswith("_randomized") else 3):
        args[i] = "({}) * {}".format(args[i], number(factor))
    return "{}({})".format(name, ", ".join(args))


def dynamic_property(element, key, factor, area, pair):
    prop = QgsProperty()
    variant = QgsXmlUtils.readVariant(element)
    if not prop.loadVariant(variant):
        raise ValueError("Cannot read data-defined " + key)
    source = prop.asExpression()
    if not source:
        return
    output_factor = factor**2 if area else factor
    transform = variant.get("transformer", {}).get("d", {})
    if "minSize" in transform and "@value" not in source.lower():
        # Keep the QGIS size assistant editable, including its input range.
        for item in ("minSize", "maxSize", "nullSize"):
            if item in transform:
                transform[item] = float(transform[item]) * output_factor
        replace_property(element, key, variant)
        return
    f = number(factor)
    # Bind once: evaluating a random offset twice can change its direction.
    if pair or key == "customDash":
        sep = ";" if key == "customDash" else ","
        # Both array and delimited-string expressions are legal.
        result = f"""with_variable('resize_parts', (
{source}
), array_to_string(array_foreach(
    if(try(array_length(@resize_parts), -1) >= 0,
       @resize_parts, string_to_array(@resize_parts, '{sep}')),
    to_real(@element) * {f}), '{sep}'))"""
        original = f"""if(try(array_length(@value), -1) >= 0,
    array_foreach(@value, @element / {f}),
    array_to_string(array_foreach(string_to_array(@value, '{sep}'),
        to_real(@element) / {f}), '{sep}'))"""
    else:
        result = "(\n{}\n) * {}".format(source, number(output_factor))
        original = "@value / " + f
    # QGIS exposes the *already scaled* static fallback in @value.
    if re.search(r"@value\b", source, re.I):
        result = "with_variable('value', {}, {})".format(original, result)
    expr = QgsExpression(result)
    if expr.hasParserError() and not QgsExpression(source).hasParserError():
        raise ValueError(key + ": " + expr.parserErrorString())
    new = QgsProperty.fromExpression(result, prop.isActive())
    replace_property(element, key, new.toVariant())


def replace_property(element, key, variant):
    replacement = QgsXmlUtils.writeVariant(variant, element.ownerDocument())
    replacement.setAttribute("name", key)
    element.parentNode().replaceChild(replacement, element)


def scale_limits(encoded, factor):
    # Only the millimeter clamps scale, never the map scale denominators.
    parts = encoded.split(",")
    if len(parts) == 6:
        for i in (3, 5):
            parts[i] = multiply(parts[i], factor)
    return ",".join(parts)


def scale_options(parent, factor):
    kind = parent.attribute("class")
    effect = parent.tagName() == "effect"
    options = parent.firstChildElement("Option")
    entries = [(e, e.attribute("name"), "value") for e in elements(options, "Option")]
    entries += [(e, e.attribute("k"), "v") for e in elements(parent, "prop")]
    values = {k: e.attribute(a) for e, k, a in entries}

    def relative(k):
        # Raster percentages refer to an unscaled source image. Pattern
        # percentages refer to spacing or line length and must remain ratios.
        if kind in ("RasterMarker", "AnimatedMarker", "RasterFill") and k in (
            "width",
            "height",
            "size",
        ):
            return False
        return values.get(k + "_unit") in ("Percentage", "%")

    dd_tag = (
        "data-defined-properties"
        if parent.tagName() == "renderer-v2"
        else "data_defined_properties"
    )
    dd = parent.firstChildElement(dd_tag).firstChildElement("Option")
    overrides = [
        entry
        for group in elements(dd, "Option")
        if group.attribute("name") == "properties"
        for entry in elements(group, "Option")
    ]
    raster_native = (
        kind == "RasterFill"
        and values.get("width") == "0"
        and values.get("height", "0") == "0"
        and not any(e.attribute("name") in ("width", "height") for e in overrides)
    )
    for e, k, a in entries:
        val = e.attribute(a)
        if not val:
            continue
        if k.endswith(("_map_unit_scale", "_unit_scale")) and val.startswith("3x:"):
            e.setAttribute(a, scale_limits(val, factor))
        elif kind == "GeometryGenerator" and k == "geometryModifier":
            e.setAttribute(a, wave_expression(val, factor))
        elif kind == "LinearReferencing" and k == "text_format":
            doc = QDomDocument()
            doc.setContent(val)
            if not doc.documentElement().isNull():
                scale_tree(doc.documentElement(), factor, True)
                e.setAttribute(a, doc.toString())
        elif kind == "LinearReferencing" and k == "interval":
            continue  # measured station, not decorative spacing
        elif raster_native and k in ("width", "width_unit"):
            e.setAttribute(a, number(100 * factor) if k == "width" else "Percentage")
        elif k == "density_area":
            e.setAttribute(a, multiply(val, factor**2))
        elif k in (EFFECTS if effect else LENGTHS) or (kind == "VectorField" and k == "scale"):
            if not relative(k):
                value = multiply(val, factor)
                if k == "blur_radius":
                    value = str(round(float(value)))
                e.setAttribute(a, value)

    for e in overrides:
        key = e.attribute("name")
        if key not in DYNAMIC or relative(DYNAMIC[key]):
            continue
        if kind == "LinearReferencing" and key == "interval":
            continue
        area = key == "size" and values.get("scale_method") == "area"
        pair = key == "offset" and "," in values.get("offset", "")
        dynamic_property(e, key, factor**2 if key == "densityArea" else factor, area, pair)


def scale_text_attributes(node, factor):
    """Return the names of relative lengths so their overrides stay relative too."""
    tag = node.tagName()
    relative = set()
    if tag not in TEXT_LENGTHS:
        return relative
    units = {
        "xOffset": "offset",
        "yOffset": "offset",
        "shapeSizeX": "shapeSize",
        "shapeSizeY": "shapeSize",
        "shapeRadiiX": "shapeRadii",
        "shapeRadiiY": "shapeRadii",
        "shapeOffsetX": "shapeOffset",
        "shapeOffsetY": "shapeOffset",
        "shadowOffsetDist": "shadowOffset",
        "maskSize2": "maskSize",
    }
    for key in TEXT_LENGTHS[tag]:
        base = units.get(key, key)
        # Older QGIS stores only a line height multiplier, without a unit.
        default = "Percentage" if key in ("multilineHeight", "tabStopDistance") else ""
        unit = node.attribute(base + "Unit", node.attribute(base + "Units", default))
        if unit in ("Percentage", "%"):
            relative.add(key)
            continue
        if node.hasAttribute(key):
            value = multiply(node.attribute(key), factor)
            if tag == "rendering":
                value = str(max(1, round(float(value)))) if float(value) > 0 else "0"
            node.setAttribute(key, value)
    if tag == "text-style" and "tabStopDistance" not in relative:
        for tab in elements(node.firstChildElement("tabPositions"), "tab"):
            tab.setAttribute("position", multiply(tab.attribute("position"), factor))
    attrs = node.attributes()
    for i in range(attrs.count()):
        name = attrs.item(i).nodeName()
        if name.endswith("MapUnitScale") and node.attribute(name).startswith("3x:"):
            node.setAttribute(name, scale_limits(node.attribute(name), factor))
    return relative


def scale_tree(root, factor, text=False):
    tag = root.tagName()
    if tag in ("layer", "effect", "symbol", "renderer-v2"):
        scale_options(root, factor)
    if tag in ("rampLegendSettings", "legend"):
        return
    for attr in ("sizeMapUnitScale", "radius_map_unit_scale", "toleranceUnitScale"):
        encoded = root.attribute(attr)
        if encoded.startswith("3x:"):
            root.setAttribute(attr, scale_limits(encoded, factor))
    if text:
        scale_text_attributes(root, factor)
    for k in ATTRIBUTES.get(tag, ()):
        if root.hasAttribute(k) and root.attribute(k + "Unit") != "Percentage":
            root.setAttribute(k, multiply(root.attribute(k), factor))
    for child in elements(root):
        if child.tagName() not in ("Option", "prop", "data_defined_properties"):
            scale_tree(child, factor, text)


def resized(renderer, factor):
    """Build an independent renderer. The caller owns the result."""
    if not math.isfinite(factor) or factor <= 0:
        raise ValueError("Choose a positive scale.")
    if factor == 1:
        return renderer.clone()
    doc = QDomDocument()
    context = QgsReadWriteContext()
    root = renderer.save(doc, context)
    doc.appendChild(root)
    scale_tree(root, factor)
    result = QgsFeatureRenderer.load(root, context)
    if result is None or result.type() != renderer.type():
        raise ValueError("Cannot restore renderer " + renderer.type())
    # Some renderers silently drop layers they cannot reconstruct.
    restored_doc = QDomDocument()
    restored = result.save(restored_doc, context)
    if layer_classes(root) != layer_classes(restored):
        raise ValueError("QGIS could not preserve every symbol layer.")
    return result


def layer_classes(root):
    layers = root.elementsByTagName("layer")
    return sorted(layers.at(i).toElement().attribute("class") for i in range(layers.count()))

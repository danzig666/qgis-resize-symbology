"""Label lengths and placement. Coordinates and anchor fractions are never lengths."""

from qgis.PyQt.QtXml import QDomDocument
from qgis.core import QgsAbstractVectorLayerLabeling, QgsReadWriteContext

from .scaling import (
    dynamic_property,
    elements,
    multiply,
    scale_limits,
    scale_tree,
    scale_text_attributes,
)

# QgsPalLayerSettings and QgsTextFormat use different names for the same
# dimensions. Map overrides to the static property which supplies its units.
OVERRIDES = {
    "Size": "fontSize",
    "FontLetterSpacing": "fontLetterSpacing",
    "FontWordSpacing": "fontWordSpacing",
    "MultiLineHeight": "multilineHeight",
    "TabStopDistance": "tabStopDistance",
    "BufferSize": "bufferSize",
    "MaskBufferSize": "maskSize2",
    "ShapeSizeX": "shapeSizeX",
    "ShapeSizeY": "shapeSizeY",
    "ShapeOffset": "shapeOffsetX",
    "ShapeRadii": "shapeRadiiX",
    "ShapeBorderWidth": "shapeBorderWidth",
    "ShadowOffsetDist": "shadowOffsetDist",
    "ShadowRadius": "shadowRadius",
    "LabelDistance": "dist",
    "OffsetXY": "xOffset",
    "RepeatDistance": "repeatDistance",
    "OverrunDistance": "overrunDistance",
    "MaximumDistance": "maximumDistance",
    "LabelMarginDistance": "labelMarginDistance",
    "RemoveDuplicateDistance": "minDistanceToDuplicates",
    "FontMinPixel": "fontMinPixelSize",
    "FontMaxPixel": "fontMaxPixelSize",
}
CALLOUTS = {
    "MinimumCalloutLength": "minLength",
    "OffsetFromAnchor": "offsetFromAnchor",
    "OffsetFromLabel": "offsetFromLabel",
    "Margins": "margins",
    "WedgeWidth": "wedgeWidth",
    "CornerRadius": "cornerRadius",
}


def overrides(options, names, relative, factor):
    for group in elements(options, "Option"):
        if group.attribute("name") != "properties":
            continue
        for item in elements(group, "Option"):
            key = item.attribute("name")
            if key in names and names[key] not in relative:
                dynamic_property(
                    item,
                    key,
                    factor,
                    False,
                    key in ("OffsetXY", "ShapeOffset", "ShapeRadii", "Margins"),
                )


def scale_callout(callout, factor):
    options = {
        e.attribute("name"): e for e in elements(callout.firstChildElement("Option"), "Option")
    }
    relative = {
        k[:-4]
        for k, e in options.items()
        if k.endswith("Unit") and e.attribute("value") == "Percentage"
    }
    for key, element in options.items():
        value = element.attribute("value")
        if key == "ddProperties":
            overrides(element, CALLOUTS, relative, factor)
        elif key in ("lineSymbol", "fillSymbol", "markerSymbol") and value:
            # Callouts store QGIS symbols as escaped XML in a string option.
            doc = QDomDocument()
            doc.setContent(value)
            if doc.documentElement().tagName() != "symbol":
                raise ValueError("Cannot read callout symbol")
            scale_tree(doc.documentElement(), factor)
            element.setAttribute("value", doc.toString())
        elif key in CALLOUTS.values() and key not in relative and value:
            element.setAttribute("value", multiply(value, factor))
        elif key.endswith("MapUnitScale") and value.startswith("3x:"):
            element.setAttribute("value", scale_limits(value, factor))


def scale_settings(settings, factor):
    relative = set()
    collections = []

    def visit(node):
        tag = node.tagName()
        if tag in ("symbol", "effect"):
            scale_tree(node, factor)
            return
        if tag == "callout":
            scale_callout(node, factor)
            return
        if tag == "dd_properties":
            collections.append(node.firstChildElement("Option"))
            return
        relative.update(scale_text_attributes(node, factor))
        for child in elements(node):
            visit(child)

    visit(settings)
    for collection in collections:
        overrides(collection, OVERRIDES, relative, factor)


def resized_labels(labeling, factor):
    """Round-trip the full rule tree, including disabled rules, using QGIS XML."""
    if factor == 1:
        return labeling.clone()
    doc = QDomDocument()
    context = QgsReadWriteContext()
    root = labeling.save(doc, context)
    doc.appendChild(root)
    settings = root.elementsByTagName("settings")
    for i in range(settings.count()):
        scale_settings(settings.at(i).toElement(), factor)
    result = QgsAbstractVectorLayerLabeling.create(root, context)
    if (
        result is None
        or result.type() != labeling.type()
        or result.subProviders() != labeling.subProviders()
    ):
        raise ValueError("QGIS could not preserve the labeling rules.")
    return result

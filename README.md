<p align="center"><img src="icon.png" width="72" alt=""></p>
<h1 align="center">Resize Symbology for QGIS</h1>
<p align="center">Scale a whole vector style with one percentage, from the smallest outline to the space between markers.</p>
<p align="center">
  <a href="https://github.com/danzig666/qgis-resize-symbology/releases/download/v2.0.0/ResizeSymbology-2.0.0.zip"><strong>Download the plugin ZIP</strong></a> ·
  <a href="#installation">Installation</a> ·
  <a href="https://github.com/danzig666/qgis-resize-symbology/releases">Releases</a> ·
  <a href="https://github.com/danzig666/qgis-resize-symbology/issues">Report an issue</a>
</p>

<p align="center"><img src="preview.png" width="539" alt="The live QGIS preview shows a trail of paw prints at its original size and at 200 percent."></p>

At **200%**, the paw prints double in size. The distance between them, the gap on either side of the path and the dashes down the middle double too. You can make the same adjustment across a single layer, a group or the entire project.

## Installation

Requires **QGIS 3.14 or later in the 3.x series, or QGIS 4.x**.

1. Download [ResizeSymbology-2.0.0.zip](https://github.com/danzig666/qgis-resize-symbology/releases/download/v2.0.0/ResizeSymbology-2.0.0.zip). Leave it zipped. The source archives GitHub generates have a different folder layout.
2. In QGIS, open **Plugins → Manage and Install Plugins → Install from ZIP**.
3. Choose the file, click **Install Plugin** and enable **ResizeSymbology** if needed.

## Resize a style

1. Select vector layers or groups in the Layers panel. A layer selected both directly and through a group is counted once.
2. Open **Resize Symbology** from the toolbar or Plugins menu. Check the layer count at the top.
3. Try **50%** to halve lengths or **150%** to enlarge them by half. You can also type a percentage.
4. Use the dropdowns to inspect a layer and symbol. The preview updates as you change the scale.
5. Click **Resize** to apply the percentage to every listed layer, or **Cancel** to leave the map unchanged.

> [!IMPORTANT]
> With no selection, the scope is the **entire project**. The preview dropdowns only change the sample. Save a project copy before large edits. Each run scales the current style and there is no dedicated undo command.

## More examples

| Wave line at 200% | Textured fill at 200% |
| --- | --- |
| ![Wave amplitude, wavelength and stroke width double](docs/screenshots/wave.png) | ![Sketchy fill with larger dots along the polygon boundary](docs/screenshots/sketchy.png) |
| The wave gets taller, wider and thicker. | The dots grow and spread farther from the edge. Random positions vary between renders. |

## What changes

| Component | Measurements that scale |
| --- | --- |
| Markers and nested symbols | Size, ellipse axes, outlines, offsets and symbol buffers |
| Linework | Stroke width, dash lengths and gaps, trim distances, marker intervals, hashes and arrowheads |
| Fills | Pattern spacing, displacement, raster and SVG dimensions, density area |
| Effects | Shadow offsets, blur, glow spread and translation |
| Data-defined styles | Dimension expressions, field-driven sizes and size assistant output ranges |

A 2× length change means a 4× area change. The plugin accounts for this in density areas and area-based dynamic marker sizes. Angles, colors, random seeds and scale denominators stay fixed.

Only the active 2D vector renderer changes. The plugin prepares the replacements in memory before applying them. Feature geometry, labels, diagrams, other named styles, raster layers, 3D styles and the style library stay untouched.

### Limits

- The cards use QGIS legend samples. Large symbols can clip, and expressions that need feature attributes may look different on the map.
- Data-defined dimensions may become expressions that wrap the original calculation. The plugin recognizes top-level wave functions. Check other geometry expressions, external artwork and third-party symbol layers manually.
- Integer radii, zero-width hairlines and rendering limits can affect proportions. Extreme scales can make dense patterns expensive to render.

## Testing

The Windows test run covered **614 symbols**, **1,313 symbol layers** and **18 symbol-layer types** on QGIS 3.14.16, 3.26.3, 3.40.8, 3.44.9 and 4.4.0. The suite checks dimensions and unchanged properties, exercises the dialog and generates before-and-after swatches. Swatch tests verify that rendering succeeds, not pixel equality.

Run from the repository root with the Python environment supplied by QGIS. Supply your own QGIS style database. The test opens it read-only.

```sh
python tests/test_qgis.py "path/to/symbology-style.db" --render
python tests/dialog.py
```

For headless runs, set `QT_QPA_PLATFORM=offscreen`. When [reporting an issue](https://github.com/danzig666/qgis-resize-symbology/issues), include your QGIS version, the scale percentage and a small example style you can share publicly.

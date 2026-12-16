<p align="center"><img src="icon.png" width="72" alt=""></p>
<h1 align="center">Resize Symbology for QGIS</h1>
<p align="center">Resize vector symbols, labels and placement distances together with one percentage.</p>
<p align="center">
  <a href="https://github.com/danzig666/qgis-resize-symbology/releases/download/v2.1.0/ResizeSymbology-2.1.0.zip"><strong>Download the plugin ZIP</strong></a> ·
  <a href="#installation">Installation</a> ·
  <a href="https://github.com/danzig666/qgis-resize-symbology/releases">Releases</a> ·
  <a href="https://github.com/danzig666/qgis-resize-symbology/issues">Report an issue</a>
</p>

<p align="center"><img src="preview.png" width="539" alt="The live QGIS preview shows a trail of paw prints at its original size and at 200 percent."></p>

At **200%**, the paw prints double in size. The distance between them, the gap on either side of the path and the dashes down the middle double too. You can make the same adjustment across a single layer, a group or the entire project.

## Installation

Requires **QGIS 3.14 or later in the 3.x series, or QGIS 4.x**.

1. Download [ResizeSymbology-2.1.0.zip](https://github.com/danzig666/qgis-resize-symbology/releases/download/v2.1.0/ResizeSymbology-2.1.0.zip). Leave it zipped. The source archives GitHub generates have a different folder layout.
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

## Label placement

**Scale labels and placement too** is on by default when the selection includes labeled layers. Clear it for a symbol-only edit. Choose a label rule from the preview list to see the text sample and the base placement distances.

<p align="center"><img src="docs/screenshots/labels.png" width="539" alt="The text preview at 150 percent shows a negative horizontal offset changing from −3.5 to −5.25 millimeters."></p>

| At 150% | Result |
| --- | --- |
| 10 pt label with a 1 mm buffer | 15 pt text with a 1.5 mm buffer |
| X offset −3.5 mm and Y offset 2 mm | X offset −5.25 mm and Y offset 3 mm |
| 4 mm line gap and 15 mm repeat distance | 6 mm gap and 22.5 mm repeat distance |
| Pinned map coordinates, 35% line anchor or 23° rotation | Unchanged |

The plugin scales simple and rule-based labeling on layers where labels are enabled. This includes text spacing, absolute line heights, buffers, masks, shadows, background shapes, callouts, line overruns and placement margins where supported. Relative line heights and percentage radii stay proportional. The values shown in the dialog are base settings. Feature expressions may override them.

QGIS places labels again after a resize. A larger label may move to another candidate position or disappear when space is limited. Pinned coordinates stay fixed, but the label extends from its anchor according to its alignment. Check dense areas on the map. Font hinting can round glyph widths, and sizes embedded in HTML or custom expressions may need manual review.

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

The plugin prepares the active renderer and enabled labeling settings in memory before applying them. Feature geometry, diagrams, other named styles, raster layers, 3D styles and the style library stay untouched.

### Limits

- The cards use QGIS legend samples. Large symbols can clip, and expressions that need feature attributes may look different on the map.
- Data-defined dimensions may become expressions that wrap the original calculation. The plugin recognizes top-level wave functions. Check other geometry expressions, external artwork and third-party symbol layers manually.
- Integer radii, zero-width hairlines and rendering limits can affect proportions. Extreme scales can make dense patterns expensive to render.

## Testing

The Windows test run covered **614 symbols**, **1,313 symbol layers** and **18 symbol-layer types** on QGIS 3.14.16, 3.26.3, 3.40.8, 3.44.9 and 4.4.0. The suite checks dimensions and unchanged properties, exercises the dialog and generates before-and-after swatches. Swatch tests check that rendering succeeds. Separate label tests use synthetic layers to measure rendered point offsets, pinned positions and line gaps and check rule-based settings and callouts.

Run from the repository root with the Python environment supplied by QGIS. Supply your own QGIS style database. The test opens it read-only.

```sh
python tests/test_qgis.py "path/to/symbology-style.db" --render
python tests/dialog.py
python tests/labels_test.py
```

For headless runs, set `QT_QPA_PLATFORM=offscreen`. When [reporting an issue](https://github.com/danzig666/qgis-resize-symbology/issues), include your QGIS version, the scale percentage and a small example style you can share publicly.

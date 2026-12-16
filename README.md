<p align="center"><img src="icon.png" width="72" alt=""></p>
<h1 align="center">Resize Symbology for QGIS</h1>
<p align="center">Resize vector symbols, labels and placement distances together with one percentage.</p>
<p align="center">
  <a href="https://github.com/danzig666/qgis-resize-symbology/releases/download/v2.3.0/ResizeSymbology-2.3.0.zip"><strong>Download the plugin ZIP</strong></a> ·
  <a href="#installation">Installation</a> ·
  <a href="https://github.com/danzig666/qgis-resize-symbology/releases">Releases</a> ·
  <a href="https://github.com/danzig666/qgis-resize-symbology/issues">Report an issue</a>
</p>

| Original map | Live preview at 175% |
| --- | --- |
| ![Original trail stops, labels and dashed paths](docs/screenshots/map-100.png) | ![Larger markers, labels and dashed paths on the same QGIS map](docs/screenshots/map-175.png) |

Preview the selected layers together on your **QGIS map canvas**. Here the trail stops, labels and dashed paths grow together while the streets, parks and river stay the same.

## Installation

Requires **QGIS 3.14 or later in the 3.x series, or QGIS 4.x**.

1. Download [ResizeSymbology-2.3.0.zip](https://github.com/danzig666/qgis-resize-symbology/releases/download/v2.3.0/ResizeSymbology-2.3.0.zip). Leave it zipped. The source archives GitHub generates have a different folder layout.
2. In QGIS, open **Plugins → Manage and Install Plugins → Install from ZIP**.
3. Choose the file, click **Install Plugin** and enable **ResizeSymbology** if needed.

## Resize a style

1. Select vector layers or groups in the Layers panel. A layer selected both directly and through a group is counted once.
2. Open **Resize Symbology** from the toolbar or Plugins menu. Check the layer count at the top.
3. Try **50%** to halve lengths or **150%** to enlarge them by half. You can also type a percentage.
4. Leave **Preview on map** checked to see the result on the canvas. Toggle it off and on to compare with the original. The dropdowns control only the sample cards.
5. Click **Resize** to apply the percentage to every listed layer, or **Cancel** to leave the map unchanged.

> [!IMPORTANT]
> With no selection, the scope is the **entire project**. The preview dropdowns only change the sample. Save a project copy before large edits. Each run scales the current style and there is no dedicated undo command.

## Live map preview

<p align="center"><img src="docs/screenshots/live.png" width="539" alt="The resize dialog with map preview and label scaling enabled for two layers."></p>

**Drag the map to pan and use the mouse wheel to zoom** without closing the resize window. The preview stays active while you navigate. If a digitizing tool is active, the plugin leaves it alone. Use middle-button drag to pan in that case.

The window opens to the side and can be moved. The target list stays fixed even if the layer selection changes. Close and reopen the window to choose different targets. Removing a target layer cancels the preview.

After a short pause in typing, QGIS redraws the map using temporary layer copies. Every percentage starts from the original styles. Going from 200% to 150% applies a single 1.5× scale.

**Cancel, Escape or closing the window** removes the preview and restores the original canvas layers. Returning to 100% also brings back the original map. Only **Resize** changes the project styles. Your new map position and zoom level are kept on both Resize and Cancel. Closing the window restores the previous map tool unless you chose a different tool.

The preview follows current visibility. It skips pending feature edits, explicit canvas style overrides and children of special render groups. Ordinary layer tree groups work as usual. A canvas tied to a map theme or with rendering paused cannot show the live preview. The dialog reports these cases. **Resize** still includes the full target list. Expressions that depend on the exact layer ID can differ on temporary copies.

<details>
<summary>Inspect individual symbol layers</summary>

![Marker lines and dashes at 200 percent](preview.png)

The paw prints, spacing, offsets and dashes all double together.
</details>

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
python tests/canvas_test.py
python tests/navigation.py
```

Navigation tests send mouse drag and wheel events to a QGIS canvas, then verify the view and active map tool after closing the dialog. Canvas tests compare QGIS map images before preview, after cancellation and after applying the scale. They also check pending edits, original styles, layer order, extent and the project’s unsaved-change flag.

For headless runs, set `QT_QPA_PLATFORM=offscreen`. When [reporting an issue](https://github.com/danzig666/qgis-resize-symbology/issues), include your QGIS version, the scale percentage and a small example style you can share publicly.

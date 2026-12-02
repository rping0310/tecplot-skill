---
name: tecplot
description: Use Tecplot 360 to turn CFD or experimental data in CSV, DAT, or TXT files into editable .plt datasets, .lay layouts, and PNG figures. Use this skill to plot profiles, residuals, and fields from existing Tecplot data or compare cases in batch with a shared layout. Choose axes, color scales, legends, and titles for papers and presentations.
---

# Plotting with Tecplot

Deliver a dataset and layout that the user can reopen, along with a **PNG exported by Tecplot**. Given a plotting request, select the columns, build the layout, choose the scales, export the figure, and open it for inspection. The user does not need to write a macro, prepare JSON, or provide a sample figure.

## 1. Identify the data

- Inspect the header and values rather than guessing the format from the extension. Distinguish plain text tables, native Tecplot ASCII datasets with `VARIABLES` or `ZONE` records, binary `.plt` files with a `#!TDV` signature, and other native formats. Open existing Tecplot datasets directly in Tecplot to preserve zones, time information, mesh connectivity, and whether variables are nodal or cell-centered.
- For text tables, check the encoding, delimiter, comments, column names and units, valid row count, finite values, ranges, and missing values. `scripts/figure.py` accepts commas, semicolons, tabs, or whitespace as delimiters, `#` comments, and Fortran D exponents. For a headerless file, supply every column name with `--names`. For multiline headers, segmented solver logs, or spreadsheets, first write a small parser that produces a table. Record the column mapping and any excluded rows. Do not replace missing values with zeros or draw a line across a gap.
- Preserve the source files. Confirm the quantity, units, time, profile location, and coordinate directions being compared. Cases can have different mesh sizes, but their variables and zones must represent the same quantities and regions and be mapped accordingly. If units are missing, use the known column name. Ask for clarification only if the physical quantity is ambiguous.

## 2. Create the `.plt` dataset and `.lay` layout

The script writes **Tecplot ASCII text** with a `.plt` extension. This is distinct from the binary PLT format. A minimal single-curve dataset looks like this:

```text
VARIABLES = "x/L" "T (K)"
ZONE T="Run A", I=2, F=POINT
0 298.15
1 301.28
```

Use multiple Y columns for curves sampled at the same X values. For different sampling locations, methods, or published reference points, use separately named zones rather than inventing a common grid. For a regular 2D grid, use `I=nx, J=ny, F=POINT` with one point per row and I varying fastest. Check that the coordinate pairs are unique, the grid is complete, and the row count equals the number of grid points. Preserve the original I/J order for curvilinear grids. Unstructured meshes require actual nodes and connectivity. Do not reshape scattered points or staggered-grid velocities directly into a regular field. Put line styles, widths, and colors in the `.lay` file; do not add `LS=` or other style settings to `ZONE`.

Start the layout with `#!MC 1410`. Assign a relative data path with `$!VarSet |LFDSFN1|` and load it with `$!ReadDataSet '|LFDSFN1|'` so the layout can move with its data and accept dataset substitutions in batch mode. Variable, zone, and map indices start at 1. For XY curves, explicitly assign the zone and X/Y variables with `$!LineMap`. For field plots, configure `$!TwoDAxis`, `$!FieldMap`, and `$!GlobalContour`.

The dataset `TITLE` is not a visible plot title. Use `$!AttachText` to name the quantity, profile, or method and any known conditions. Leave space at the top of the frame. Label axes and color bars with units or the appropriate normalized quantity.

## 3. Choose each axis and color scale separately

1. For **the regions and variables actually plotted**, determine each case's minimum, maximum, quantiles, and sign. Compute the combined range across comparable cases. Check for peaks, outliers, constant fields, small variations, and differences in order of magnitude. Convert units before comparing cases. For binary data, obtain values through Tecplot or a compatible reader rather than inferring them from filenames.
2. To compare absolute magnitudes or peaks, prefer a common range that includes all data. To compare shapes, it can be useful to share X but set Y ranges by group or by case. If one extreme case flattens the other curves, keep the full-range comparison and add a clearly labeled detail view, or group cases by a meaningful magnitude range. Do not clip extremes at a quantile. For a constant quantity, label its value and display a small, nonzero interval around it.
3. Consider a logarithmic Y axis for positive residuals spanning several orders of magnitude. Investigate zeros or negative values rather than adding an arbitrary epsilon. Use a diverging color map centered on zero for signed deviations from a meaningful zero reference. A sequential color map suits nonnegative temperature differences or error magnitudes. When using separate color scales to show shapes, give each plot a numeric color bar and label it “Individual color scale.” Equal colors then need not represent equal values. Preserve the physical aspect ratio when comparing square flow domains.
4. Choose legible tick intervals and avoid overlapping labels or meaningless decimal places. Place legends in unused space, clear of peaks and vortex cores. Inspect the figure at its intended display size: a small slide panel may need fewer ticks and a larger title rather than more pixels.

## 4. Run the export

Use Python with Pillow installed and a Tecplot 360 installation that supports batch export. Set `TEC360_EXE` to the absolute path to the executable, or add `tec360` to `PATH`. Run the following commands from the skill directory. When working elsewhere, resolve `scripts/figure.py` relative to the loaded skill's root. Pass a new output directory to `--out`.

```sh
python scripts/figure.py xy history.csv --x Iteration --y Momentum Continuity --ylabel "Relative residual" --log-y --title "Residual history" --out plot_history
python scripts/figure.py field temperature.dat --x "x (m)" --y "y (m)" --value "T (K)" --title "Temperature at steady state" --out plot_temperature
python scripts/figure.py render comparison.lay --region AllFrames --width 2400
```

Both `xy` and `field` produce `figure.plt`, `figure.lay`, and `figure.PNG`. `field` handles one scalar on a complete rectilinear grid. For streamlines, construct the vector field from the actual U and V components and set seed locations before exporting. For composite plots, multiple axes, or unstructured grids, create a suitable layout using the Tecplot manuals, then use `render`. If a PNG with the same name already exists, save the new layout under a different name or in a new directory with its referenced data files.

### Reuse one layout for A.plt, B.plt, and C.plt

Check each file's variable names and order, units, zone meanings, and zone count. Remap or group cases as needed before applying the shared `.lay`. Create `scales.json` using the criteria in section 3; the numbers below are illustrative. Specify only the `x`, `y`, and `levels` settings that need overrides. An omitted setting retains the layout's behavior on load, whether automatic or fixed. The `note` appears on the figure: use it to identify a different scale, in the same language as the plot.

```json
{"plot":"xy","cases":{
  "A":{"x":[0,1000],"y":[0,1.2]},
  "B":{"x":[0,1000],"y":[0,1.2]},
  "C":{"x":[0,1000],"y":[0,12],"note":"Different Y scale"}
}}
```

```sh
python scripts/figure.py batch comparison.lay A.plt B.plt C.plt --scales scales.json --out comparison_png --width 1800
```

The script substitutes each dataset using `AltDataLoadInstructions` in `$!OpenLayout`. It writes `A.PNG`, `B.PNG`, `C.PNG`, and a copy of the scale settings for reproducibility. For `"plot": "field"`, use `levels` to specify contour boundaries. Overrides apply to the current frame's first axis set or first contour group. If multiple frames or contour groups need separate overrides, activate each frame, configure its groups, then export with `ExportRegion = AllFrames`.

The template should load a single native dataset. Use a title common to all cases; the batch script adds the case name. If the user wants **curves overlaid on one plot**, use a single layout with multiple zones and line maps rather than exporting one PNG per case.

## 5. Style and verification

- When comparing numerical solutions with experimental or published benchmarks, distinguish numerical methods by line style and show independent observations as unconnected symbols. Label each panel of a field comparison. Share a color bar only when the variable, units, and scale all match.
- Label only conditions and sources documented in the original data. An image can guide layout choices but is not a substitute for the original numeric series. When reusing a layout, recheck fixed ranges, variable indices, and legend positions.
- For new syntax, consult the Scripting Guide, Data Format Guide, and User's Manual for the installed Tecplot version. The [official batch processing guide](https://tecplot.azureedge.net/products/360/current/help/users_manual/batch.html) describes the command-line workflow.
- Run `tec360 -b -p export.mcr`. The macro opens the layout, sets `ExportFormat = PNG`, `ImageWidth`, and `ExportFName`, and then calls `$!Export`. If export fails, inspect the batch log and check the license, paths, headers, variables, and visible region. An old PNG or a zero exit code alone does not establish success.
- Open the exported PNG. Check that the title, legend, and axes are visible in full. Verify the plotted range, number of methods, and extrema against the source data. For batch output, confirm that the cases with the smallest and largest values loaded the correct datasets and that individual scales are labeled. A contact sheet can help review every image. Report the output location, scale choices, treatment of units and missing values, and any cases that could not be exported.

# Tecplot plotting skill

Convert numeric tables into editable Tecplot datasets and layouts, then export the figures as PNGs. Use the skill with OpenCode or run the script from the command line. Multiple cases can share a layout while using different axis ranges and color scales.

## Setup and quick start

1. Place this directory in `.opencode/skills/tecplot/` within an OpenCode project, or in OpenCode's global skills directory.
2. Install Python 3.8 or later. Activate a Python virtual environment and run `python -m pip install -r requirements.txt` from the skill directory.
3. Install and activate Tecplot 360 with batch export support. Add `tec360` to `PATH` or set `TEC360_EXE` to the absolute path to the executable.

Try the included synthetic dataset. Use a new directory for `demo_plot`:

```sh
python scripts/figure.py xy examples/response.csv --x "Time (s)" --y "Signal (V)" --title "Sensor response" --out demo_plot
```

The `demo_plot` directory will contain `figure.plt`, `figure.lay`, and `figure.PNG`. You can also ask your agent: “`@tecplot` Plot signal versus time from this CSV.” See [SKILL.md](SKILL.md) for batch comparisons, data formats, and scale selection.

The code, skill documentation, and synthetic example are released under the [MIT License](LICENSE). Tecplot 360 is commercial software and requires a separate license.

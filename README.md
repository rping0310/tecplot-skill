# Tecplot plotting skill

Convert numeric tables into editable Tecplot datasets and layouts, then export the figures as PNGs. Use it with an agent that supports [Agent Skills](https://agentskills.io/) or run the script from the command line. Multiple cases can share a layout while using different axis ranges and color scales.

## Install the skill

Keep the full folder, including `scripts/figure.py`, and name it `tecplot` to match `SKILL.md`.

| Platform | Installation |
| --- | --- |
| Cursor, OpenCode, or Codex (local) | Clone this repository into your project's `.agents/skills/tecplot/`. |
| Claude Code (local) | Clone this repository into your project's `.claude/skills/tecplot/`. |
| [Claude web](https://support.claude.com/en/articles/12512180-use-skills-in-claude) | Zip the `tecplot/` folder with `tecplot/SKILL.md` inside, then upload it under **Customize → Skills**. |
| [ChatGPT web](https://help.openai.com/en/articles/20001066-skills-in-chatgpt) | If your plan and workspace offer Skills, upload the package under **Plugins → Skills → Add**. Otherwise, you can provide `SKILL.md` as instructions for a chat, but that does not install the skill or its script. |

For example, from your project root:

```sh
git clone https://github.com/rping0310/tecplot-skill.git .agents/skills/tecplot
```

## Run Tecplot locally

Loading the skill does not give the agent access to Tecplot on your computer. A genuine Tecplot PNG requires an execution environment with licensed Tecplot 360 and batch export support. If a web or cloud agent cannot run `tec360`, ask it to prepare the `.plt` dataset and `.lay` layout and provide the export command. Keep the two files together and run the command locally; the PNG has not yet been exported.

1. Install Python 3.8 or later. Activate a Python virtual environment and run `python -m pip install -r requirements.txt` from the skill directory.
2. Install and activate Tecplot 360. Add `tec360` to `PATH` or set `TEC360_EXE` to the absolute path to the executable.

Try the included synthetic dataset. Use a new directory for `demo_plot`:

```sh
python scripts/figure.py xy examples/response.csv --x "Time (s)" --y "Signal (V)" --title "Sensor response" --out demo_plot
```

The `demo_plot` directory will contain `figure.plt`, `figure.lay`, and `figure.PNG`. To export a layout you've already prepared, run `python scripts/figure.py render path/to/figure.lay` from the skill directory. You can also ask your agent: “Use the `tecplot` skill to plot signal versus time from this CSV.” See [SKILL.md](SKILL.md) for batch comparisons, data formats, and scale selection.

The code, skill documentation, and synthetic example are released under the [MIT License](LICENSE). Tecplot 360 is commercial software and requires a separate license.

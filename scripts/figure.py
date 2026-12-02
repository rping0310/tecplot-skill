"""Build an editable Tecplot bundle from a numeric table, or export a trusted layout."""
import argparse
import csv
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from uuid import uuid4

from PIL import Image


def label(value):
    if not value.strip() or any(c in value for c in "\"'|\\\r\n\x00"):
        raise ValueError(f'Unsafe/empty macro label: {value!r}; supply a plain label.')
    return value


def table(a, columns):
    lines = [(n, s.strip()) for n, s in enumerate(a.input.read_text(encoding=a.encoding).splitlines(), 1)
             if s.strip() and not s.lstrip().startswith('#')]
    if not lines:
        raise ValueError('Empty table')
    first = lines[0][1]
    if re.match(r'(?i)^(TITLE\s*=|VARIABLES\s*=|ZONE\s)', first):
        raise ValueError('Native Tecplot dataset: preserve its zones and use a matching layout.')
    sep = next((c for c in ('\t', ';', ',') if c in first), None)
    def split(s):
        return [x.strip() for x in next(csv.reader([s], delimiter=sep, strict=True))] if sep else s.split()
    names = a.names or split(first)
    if len(set(names)) != len(names) or not set(columns) <= set(names):
        raise ValueError(f'Need unique headers and all selected columns; available: {names}')
    idx = [names.index(c) for c in columns]
    rows = []
    for n, s in (lines if a.names else lines[1:]):
        try:
            cells = split(s)
            if len(cells) != len(names):
                raise ValueError('column count differs from header')
            row = tuple(float(cells[i].replace('D', 'E').replace('d', 'e')) for i in idx)
            if not all(map(math.isfinite, row)):
                raise ValueError('nonfinite value; choose a missing-data policy')
            rows.append(row)
        except (IndexError, ValueError, csv.Error) as e:
            raise ValueError(f'{a.input}:{n}: {e}') from e
    if len(rows) < 2:
        raise ValueError('Need at least two samples')
    return rows


def generate(a):
    field = a.mode == 'field'
    cols = [a.x, a.y, a.value] if field else [a.x, *a.y]
    if len(set(cols)) != len(cols):
        raise ValueError('Select distinct columns')
    title = label(a.title)
    rows = table(a, cols)
    if field:
        xs, ys = ({r[k] for r in rows} for k in (0, 1))
        if min(len(xs), len(ys)) < 2 or len(rows) != len(xs)*len(ys) or len({r[:2] for r in rows}) != len(rows):
            raise ValueError('Not a complete unique rectilinear grid; need topology, not a reshape.')
        rows.sort(key=lambda r: (r[1], r[0]))
    elif a.log_y and any(min(r[1:]) <= 0 for r in rows):
        raise ValueError('Log Y needs positive values; inspect zero/negative residuals first.')
    dims = f'I={len(xs)}, J={len(ys)}' if field else f'I={len(rows)}'
    headers = ' '.join(f'"{label(c)}"' for c in cols)
    plot = 'Cartesian2D' if field else 'XYLine'
    lay = f'''#!MC 1410
$!VarSet |LFDSFN1| = '\"figure.plt\"'
$!SetStyleBase Factory
$!ReadDataSet '|LFDSFN1|'
  InitialPlotType = {plot}
$!PlotType = {plot}
$!FrameLayout ShowHeader = No
'''
    if field:
        lay += '''$!GlobalContour 1 Var = 3
$!GlobalContour 1 ColorMapName = 'Sequential - Viridis'
$!GlobalContour 1 Legend{Show = Yes}
$!ContourLevels ResetToNice
  ContourGroup = 1
  ApproxNumValues = 12
$!FieldMap [1] Contour{ContourType = Flood}
$!FieldLayers ShowMesh = No
$!FieldLayers ShowContour = Yes
$!FieldLayers ShowEdge = No
'''
    else:
        lay += '$!DeleteLineMaps\n'
        colors = ['Blue', 'Red', 'Black', 'Purple', 'Green', 'Cyan']
        for i, c in enumerate(cols[1:], 1):
            lay += f'''$!LineMap [{i}]
  Name = '{label(c)}'
  Assign {{Zone = 1 XAxisVar = 1 YAxisVar = {i+1}}}
  Lines {{Color = {colors[(i-1)%len(colors)]} LinePattern = {['Solid','Dashed','Dotted'][(i-1)%3]} LineThickness = 0.45}}
'''
        lay += f'$!ActiveLineMaps = [1-{len(cols)-1}]\n$!GlobalLinePlot Legend{{Show = {"Yes" if len(cols)>2 else "No"}}}\n'
        if a.log_y:
            lay += '$!XYLineAxis YDetail 1 {CoordScale = Log}\n'
        for axis, text in [('X', a.xlabel or cols[0]), ('Y', a.ylabel or (cols[1] if len(cols)==2 else None))]:
            if text is None:
                raise ValueError('Supply --ylabel for multiple series (quantity and unit).')
            lay += f"$!XYLineAxis {axis}Detail 1 {{Title {{TitleMode = UseText Text = '{label(text)}'}}}}\n"
    lay += f'''$!View Fit
$!AttachText
  AnchorPos {{X = 50 Y = 97}}
  Anchor = HeadCenter
  TextShape {{Height = 18}}
  Text = '{title}'
$!SetStyleBase Config
'''
    a.out.mkdir(parents=True, exist_ok=False)
    with (a.out/'figure.plt').open('w', encoding='utf-8') as f:
        f.write(f'TITLE = "{title}"\nVARIABLES = {headers}\nZONE T="{title}", {dims}, F=POINT\n')
        for row in rows:
            f.write(' '.join(format(x, '.17g') for x in row)+'\n')
    path = a.out/'figure.lay'
    path.write_text(lay, encoding='utf-8')
    return path


def scale_commands(spec, plot):
    if not isinstance(spec, dict) or set(spec)-{'x','y','levels','note'}:
        raise ValueError('Case scale keys: x, y, levels, note')
    result = ''
    for key in ('x','y','levels'):
        if key not in spec:
            continue
        v = spec[key]
        if not isinstance(v,list) or len(v)<2 or not all(type(n) in (int,float) and math.isfinite(n) for n in v) or any(b<=a for a,b in zip(v,v[1:])):
            raise ValueError(f'{key}: expected increasing finite numbers')
        if key=='levels':
            if plot!='field':
                raise ValueError('Contour levels require a field plot')
            result += '$!ContourLevels New\n ContourGroup = 1\n RawData\n'+str(len(v))+'\n'+''.join(f'{n:.17g}\n' for n in v)
        else:
            if len(v)!=2:
                raise ValueError(f'{key}: supply [min,max]')
            cmd, number = ('TwoDAxis','') if plot=='field' else ('XYLineAxis',' 1')
            result += f'$!{cmd} {key.upper()}Detail{number} {{RangeMin = {v[0]:.17g} RangeMax = {v[1]:.17g}}}\n'
    return result


def render(layout, width, region, case=None, dest=None, spec=None, plot=None):
    layout = layout.resolve(strict=True)
    label(layout.name)
    folder = dest.resolve() if dest else layout.parent
    out = folder/((case.stem if case else layout.stem)+'.PNG')
    if out.exists():
        raise ValueError(f'{out} exists; use a fresh bundle or move the previous PNG.')
    exe = os.environ.get('TEC360_EXE') or shutil.which('tec360')
    if not exe and os.name == 'nt' and os.environ.get('ProgramFiles'):
        candidates = sorted((Path(os.environ['ProgramFiles'])/'Tecplot').glob('Tecplot 360*/bin/tec360.exe'))
        if len(candidates) == 1:
            exe = str(candidates[0])
    if not exe:
        raise ValueError('Set TEC360_EXE to the Tecplot 360 executable or add tec360 to PATH.')
    key = 'export_'+uuid4().hex[:12]
    macro, temp, log = (folder/(key+ext) for ext in ('.mcr','.png','.log'))
    # Forward slashes keep Windows paths literal inside macro arguments.
    layname = label(layout.as_posix()) if case else layout.name
    opening = f'$!OpenLayout "{layname}"'
    if case:
        caption = case.stem + (' - '+spec['note'] if spec.get('note') else '')
        opening += f'''\n  AltDataLoadInstructions = '\"{label(case.resolve().as_posix())}\"'
{scale_commands(spec, plot)}
$!AttachText
  AnchorPos {{X = 1 Y = 1}}
  Anchor = Left
  TextShape {{Height = 11}}
  Text = '{label(caption)}' '''
    macro.write_text(f'''#!MC 1410
{opening}
$!ExportSetup ExportFormat = PNG
$!ExportSetup ImageWidth = {width}
$!ExportSetup ExportFName = "{temp.name}"
$!Export ExportRegion = {region}
$!Quit
''', encoding='utf-8')
    try:
        subprocess.run([exe,'-b','-p',macro.name], cwd=folder, timeout=180, check=True,
                       env=dict(os.environ, BATCHLOGFILE=str(log)))
        if log.exists() and re.search(r'(?im)^error:',log.read_text(errors='replace')):
            raise ValueError('Tecplot reported a batch error')
        with Image.open(temp) as im:
            im.load()
            if im.format != 'PNG' or im.width != width or im.convert('L').getextrema()[0] == im.convert('L').getextrema()[1]:
                raise ValueError('Wrong dimensions/format or blank export')
            print(f'{out} ({im.width} x {im.height})')
        temp.rename(out)
    except Exception as e:
        raise RuntimeError(f'Export failed. Inspect {log} and {macro}: {e}') from e
    macro.unlink()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='mode', required=True)
    for mode in ['xy','field','render','batch']:
        s = sub.add_parser(mode)
        s.add_argument('input', type=Path)
        s.add_argument('--width', type=int, default=1600)
        s.add_argument('--region', choices=['CurrentFrame','AllFrames'], default='CurrentFrame')
        if mode == 'batch':
            s.add_argument('cases', nargs='+', type=Path)
            s.add_argument('--scales', type=Path, required=True, help='JSON: plot (xy/field), cases keyed by basename; see SKILL.md')
            s.add_argument('--out', type=Path, required=True)
        if mode in ('xy','field'):
            s.add_argument('--out', type=Path, required=True, help='New bundle directory')
            s.add_argument('--title', required=True)
            s.add_argument('--encoding', default='utf-8-sig')
            s.add_argument('--names', nargs='+', help='Column names for a headerless numeric file')
            s.add_argument('--x', required=True)
            s.add_argument('--y', nargs=('+' if mode=='xy' else None), required=True)
            if mode=='field':
                s.add_argument('--value', required=True)
            else:
                s.add_argument('--xlabel'); s.add_argument('--ylabel'); s.add_argument('--log-y',action='store_true')
    a = p.parse_args()
    if not 32 <= a.width <= 16000:
        p.error('Use a width between 32 and 16000 px')
    if a.mode=='batch':
        src = a.input.read_text(encoding='utf-8-sig',errors='replace')
        if len(re.findall(r'(?im)^\s*\$!ReadDataSet\b',src)) != 1:
            p.error('Batch expects a shared layout with exactly one native dataset load.')
        if not re.search(r'(?im)^\s*\$!VarSet\s+\|LFDSFN1\|',src):
            p.error('Layout needs LFDSFN1 data declaration for native dataset substitution.')
        policy = json.loads(a.scales.read_text(encoding='utf-8-sig'))
        if policy.get('plot') not in ('xy','field') or set(policy.get('cases',{}))!={q.stem for q in a.cases}:
            p.error('Scale plan must specify plot and an entry for every case basename.')
        if len({q.stem.casefold() for q in a.cases}) != len(a.cases):
            p.error('Duplicate case basenames would overwrite a PNG.')
        for q in a.cases:
            if not q.is_file() or q.suffix.lower()!='.plt':
                p.error(f'Expected a readable .plt case: {q}')
            scale_commands(policy['cases'][q.stem],policy['plot'])
        a.out.mkdir(parents=True, exist_ok=False)
        (a.out/'scales.json').write_text(json.dumps(policy,indent=2,ensure_ascii=False),encoding='utf-8')
        for q in a.cases:
            render(a.input,a.width,a.region,q,a.out,policy['cases'][q.stem],policy['plot'])
    else:
        render(a.input if a.mode=='render' else generate(a), a.width, a.region)


if __name__ == '__main__':
    try:
        main()
    except (RuntimeError, ValueError, OSError) as e:
        sys.exit(str(e))

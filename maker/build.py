"""Step 1, inside a locked container: run the model's program and save the part it made. Nothing is judged here.

python -m maker.build <folder>     folder has code.py or code.scad, gets raw.brep or raw.stl, and build.json
"""
import json, re, subprocess, sys, traceback
from pathlib import Path


def run_cadquery(folder):
    import cadquery as cq
    space = {}
    exec(compile((folder / 'code.py').read_text('utf8'), 'code.py', 'exec'), space)
    if 'result' not in space:
        raise ValueError('The program must store the finished part in a variable called result.')
    result = space['result']
    if isinstance(result, cq.Assembly):
        result = result.toCompound()
    things = result.vals() if isinstance(result, cq.Workplane) else [result]
    solids = [s for t in things if isinstance(t, cq.Shape) for s in t.Solids()]
    if not solids:
        raise ValueError('result holds no solid body.')
    cq.Compound.makeCompound(solids).exportBrep(str(folder / 'raw.brep'))


def run_openscad(folder):
    code = (folder / 'code.scad').read_text('utf8')
    # Roundness is a drawing setting, not a design choice, so it is the same for everyone.
    code = '$fa = 8; $fs = 1;\n' + re.sub(r'\$f[nas]\s*=\s*[\w.]+\s*;', '', re.sub(r',\s*\$f[nas]\s*=\s*[\w.]+', '', code))
    (folder / 'clean.scad').write_text(code, 'utf8')
    r = subprocess.run(['openscad', '-o', folder / 'raw.stl', folder / 'clean.scad'], capture_output=True, text=True, timeout=90)
    if r.returncode or not (folder / 'raw.stl').exists():
        lines = [x for x in r.stderr.splitlines() if 'ERROR' in x or 'WARNING' in x or 'empty' in x]
        raise ValueError(' '.join(lines[:3]) or r.stderr[-300:])


def main(folder):
    try:
        run_cadquery(folder) if (folder / 'code.py').exists() else run_openscad(folder)
        out = dict(ok=True)
    except BaseException as e:
        spots = [f.lineno for f in traceback.extract_tb(e.__traceback__) if f.filename == 'code.py']
        line = getattr(e, 'lineno', None) if isinstance(e, SyntaxError) else (spots[-1] if spots else None)
        out = dict(ok=False, error=f'{type(e).__name__}: {e}'[:400] + (f' (line {line})' if line else ''))
    (folder / 'build.json').write_text(json.dumps(out))


if __name__ == '__main__':
    main(Path(sys.argv[1]))

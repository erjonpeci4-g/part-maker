"""Does a finer mesh change the verdict? Every known-good part is solved on the normal mesh and on one 1.4 times finer.

python -m bench.finer <n> <of>  (inside the container, writes /out/finer-<n>.json)     python -m bench.finer join  (on the laptop)
"""
import json, statistics, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent

if sys.argv[1] == 'join':
    rows = {k: v for p in (HERE / 'work').glob('finer-*.json') for k, v in json.loads(p.read_text()).items()}
    change = {w: [100 * (r['finer'][w] / r['normal'][w] - 1) for r in rows.values()] for w in ('stress', 'bend', 'raw_peak')}
    out = dict(parts=len(rows), verdict_changed=[k for k, r in rows.items() if r['normal']['ok'] != r['finer']['ok']],
               **{w: dict(typical_change=round(statistics.median(map(abs, c)), 2), largest_change=round(max(c, key=abs), 2)) for w, c in change.items()}, rows=rows)
    (HERE / 'results/finer-mesh.json').write_text(json.dumps(out, indent=1))
    print({k: v for k, v in out.items() if k != 'rows'})
    for k, r in rows.items():
        print(k, *(f'{w} {r["normal"][w]:.4g} -> {r["finer"][w]:.4g}' for w in ('stress', 'bend', 'raw_peak', 'nodes')))
else:
    from bench.run import requests
    from maker import geometry
    from maker.build import main
    from maker.families import reference
    from maker.materials import MATERIALS
    from maker.simulate import simulate
    n, of = int(sys.argv[1]), int(sys.argv[2])
    out = {}
    for name, spec in list(requests().items())[n::of]:
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'code.py').write_text(reference(spec, 'cq'))
            main(Path(d))
            solid, m = geometry.load(Path(d))[0], MATERIALS[spec['material']]
            out[name] = {}
            for label, f in (('normal', 1), ('finer', 1.4)):
                r = simulate(d, solid, spec, m, f)[0]
                out[name][label] = dict(r, ok=r['stress'] <= m['yield_'] / spec['safety'] and (not spec['bend'] or r['bend'] <= spec['bend']))
            Path(f'/out/finer-{n}.json').write_text(json.dumps(out))
            print(name, flush=True)

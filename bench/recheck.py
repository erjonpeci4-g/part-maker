"""Do the model's parts that passed still pass on a mesh 1.4 times finer? Uses the saved shapes, never runs a model's program again.

python -m bench.recheck sealed <n> <of>  (inside the container, writes /out/recheck-<n>.json)     python -m bench.recheck sealed join  (on the laptop)
"""
import collections, json, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
which = sys.argv[1]

if sys.argv[2] == 'join':
    rows = [r for p in (HERE / 'work').glob('recheck-*.json') for r in json.loads(p.read_text())
            if json.loads((HERE / 'results' / which / r['language'] / r['request'] / r['seed'] / f"{r['label']}.json").read_text('utf8'))['report']['passed']]  # still a pass after bench/regrade.py
    count = collections.Counter((r['language'], 'first' if r['label'] == 'first' else r['label'].split('-')[0], r['ok']) for r in rows)
    out = dict(passed_before=len(rows), still_pass=sum(r['ok'] for r in rows), by_way=[dict(language=l, way=w, still_passes=ok, parts=n) for (l, w, ok), n in sorted(count.items())],
               no_longer=[r for r in rows if not r['ok']])
    (HERE / f'results/{which}-finer.json').write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))
else:
    from bench.run import requests
    from maker import geometry
    from maker.materials import MATERIALS
    from maker.simulate import simulate
    n, of, specs, rows = int(sys.argv[2]), int(sys.argv[3]), requests(which), []
    passed = [p for p in sorted((HERE / 'results' / which).glob('*/*/*/*.json')) if json.loads(p.read_text('utf8'))['report']['passed']]
    for p in passed[n::of]:
        language, name, seed = p.parts[-4:-1]
        spec, saved = specs[name], HERE / 'work/jobs/results' / which / language / name / seed / p.stem
        m = MATERIALS[spec['material']]
        with tempfile.TemporaryDirectory() as d:
            r = simulate(d, geometry.load(saved)[0], spec, m, 1.4)[0]
        allowed, before = m['yield_'] / spec['safety'], json.loads(p.read_text('utf8'))['report']['sim']
        rows.append(dict(language=language, request=name, seed=seed, label=p.stem, before=round(before['stress'] / allowed, 3), after=round(r['stress'] / allowed, 3),
                         ok=bool(r['stress'] <= allowed and (not spec['bend'] or r['bend'] <= spec['bend']))))
        Path(f'/out/recheck-{n}.json').write_text(json.dumps(rows))
        print(rows[-1], flush=True)

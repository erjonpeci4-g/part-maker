"""The roundness check came after the sealed test. This measures the saved parts again with it; no model runs again.

python -m bench.regrade /out/jobs/results/sealed     (in the container, writes /out/regrade.json)
python -m bench.regrade join results/sealed          (on the laptop, corrects the saved reports)
"""
import json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
if sys.argv[1] == 'join':
    found, passes = json.loads((HERE / 'work/regrade.json').read_text()), []
    for key, problems in found.items():
        f = HERE / sys.argv[2] / f'{key}.json'
        d = json.loads(f.read_text('utf8'))
        if not problems or 'shape' not in d['report']['checks'] or d['report'].get('regraded'):
            continue
        if d['report']['passed']:
            passes.append(key)
        shape = d['report']['checks']['shape']
        shape.update(ok=False, problems=shape['problems'] + problems)
        d['report'].update(passed=False, regraded=True)
        f.write_text(json.dumps(d), 'utf8')
    print(len(found), 'parts measured again,', sum(bool(p) for p in found.values()), 'not round. No longer passed:', passes)
else:
    from maker import geometry
    from maker.roundness import check_round, round_places
    root, out = Path(sys.argv[1]), {}
    for f in sorted(root.rglob('spec.json')):
        spec = json.loads(f.read_text('utf8'))
        if round_places(spec) and any((f.parent / n).exists() for n in ('raw.brep', 'raw.stl')):
            try:
                solids = geometry.load(f.parent)
            except Exception:
                continue
            if len(solids) == 1:
                out[f.parent.relative_to(root).as_posix()] = check_round(geometry.Mesh(solids[0]), spec)
    Path('/out/regrade.json').write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))

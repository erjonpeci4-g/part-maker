"""Shape checks were added after the tests were scored (first roundness, then the whole volume). This measures every
saved part again with the checks of today; no model runs again. A false pass becomes a miss, so scores can only go down.

python -m bench.regrade 0 2                  (in the container, writes /out/again-0.json; the second one is 1 2)
python -m bench.regrade join                 (on the laptop, corrects the saved reports)
"""
import json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
# where the parts were saved: where their reports are
PLACES = {'jobs/results/practice': 'results/practice', 'jobs/results/sealed': 'results/sealed', 'jobs/work/repeat/sealed': 'work/repeat/sealed', 'jobs/work/round/sealed': 'results/round-extra/sealed'}

if sys.argv[1] == 'join':
    found = {k: v for f in (HERE / 'work').glob('again-*.json') for k, v in json.loads(f.read_text()).items()}
    for place, reports in PLACES.items():
        passed, lost, changed, missing = 0, [], 0, 0
        for f in sorted((HERE / reports).rglob('*.json')):
            d = json.loads(f.read_text('utf8'))
            if 'report' not in d:
                continue
            r, key = d['report'], f'{place}/{f.relative_to(HERE / reports).with_suffix("").as_posix()}'
            passed += r['passed']
            if 'shape' not in r['checks']:
                continue
            if key not in found:
                missing += 1
                continue
            if not found[key] or not r['checks']['shape']['ok']:  # it can only get worse, and one reason is enough
                continue
            changed += 1
            lost += [key] * r['passed']
            r['checks']['shape'] = dict(ok=False, problems=found[key])
            r.update(passed=False, regraded=True)
            f.write_text(json.dumps(d), 'utf8')
        print(f'{reports}: {passed} passes before, {len(lost)} lost {lost}, {changed} more tries with a wrong shape, {missing} not measured')
else:
    from maker import geometry
    n, of, out = int(sys.argv[1]), int(sys.argv[2]), {}
    specs = [f for place in PLACES for f in sorted(Path('/out', place).rglob('spec.json'))]
    for f in specs[n::of]:
        if any((f.parent / x).exists() for x in ('raw.brep', 'raw.stl')):
            try:
                solids = geometry.load(f.parent)
                if len(solids) == 1:
                    out[f.parent.relative_to('/out').as_posix()] = geometry.check_shape(geometry.Mesh(solids[0]), json.loads(f.read_text('utf8')))
            except Exception as e:
                print(f, e)
    Path(f'/out/again-{n}.json').write_text(json.dumps(out, indent=1))
    print(len(out), 'parts measured,', sum(bool(p) for p in out.values()), 'with a wrong shape')

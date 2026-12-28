"""How far does a second run of the same requests agree?  python -m bench.repeat sealed work/repeat

First: python -m bench.run sealed --seeds 1 --languages cadquery --modes loop --out work/repeat
"""
import json, sys

from bench.run import HERE

which, again = sys.argv[1:3]
same = dict(first_program=0, first_verdict=0, end_verdict=0)
n, met, differ = 0, [0, 0], []
for place in sorted((HERE / again / which / 'cadquery').glob('*/1')):
    name, old = place.parent.name, HERE / 'results' / which / 'cadquery' / place.parent.name / '1'
    a, b = ([json.loads(f.read_text('utf8')) for f in [p / 'first.json', *sorted(p.glob('loop-*.json'))]] for p in (old, place))
    ends = [any(r['report']['passed'] for r in x) for x in (a, b)]
    n += 1
    met = [m + e for m, e in zip(met, ends)]
    same['first_program'] += a[0]['code'] == b[0]['code']
    same['first_verdict'] += a[0]['report']['passed'] == b[0]['report']['passed']
    same['end_verdict'] += ends[0] == ends[1]
    if ends[0] != ends[1]:
        differ.append(name)
out = dict(runs=n, met_first_run=met[0], met_second_run=met[1], same=same, end_differs=differ)
(HERE / 'results/repeat.json').write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))

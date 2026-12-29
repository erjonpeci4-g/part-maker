"""Some old practice tries kept their program but not their shape. This builds those programs again (no model), so that
bench/regrade.py can measure them. The volume must be the one in the report.  python -m bench.rebuild    (on the laptop)
"""
import json

from bench.run import HERE, requests
from maker import ask
from maker.sandbox import Workshop

specs, found, shop = requests('practice'), {}, Workshop(HERE / 'work/jobs')
for f in (HERE / 'work').glob('again-*.json'):
    found |= json.loads(f.read_text())
out = {}
for f in sorted((HERE / 'results/practice').rglob('*.json')):
    d, (language, name, seed) = json.loads(f.read_text('utf8')), f.parts[-4:-1]
    key = f'jobs/results/practice/{language}/{name}/{seed}/{f.stem}'
    if 'shape' not in d['report']['checks'] or key in found:
        continue
    new = shop.make_and_grade(HERE / 'work/jobs/rebuilt' / language / name / seed / f.stem, ask.program(d['code'], language), language, specs[name])
    same = abs(new.get('volume', 0) - d['report']['volume']) < .5
    print(key, 'passed before:', d['report']['passed'], 'now:', new['passed'], '' if same else 'NOT THE SAME SHAPE', new['checks'].get('shape', {}).get('problems'), flush=True)
    if same:
        out[key] = new['checks']['shape']['problems']
shop.close()
(HERE / 'work/again-rebuilt.json').write_text(json.dumps(out, indent=1))
print(len(out), 'built again and measured')

"""Writes handoff/demo.json: every sealed run, misses included.  python -m bench.make_demo"""
import json

from bench.run import HERE, requests
from maker.families import MATERIALS

runs = []
for language in ('cadquery', 'openscad'):
    for name, spec in requests('sealed').items():
        for seed in ('1', '2'):
            place = HERE / 'results/sealed' / language / name / seed
            tries = []
            for label in ('first', 'loop-1', 'loop-2', 'loop-3'):
                if not (place / f'{label}.json').exists():
                    break
                r = json.loads((place / f'{label}.json').read_text('utf8'))['report']
                tries.append(dict(right=r['passed'], failed=[k for k, c in r['checks'].items() if not c['ok']], grams=r.get('weight'),
                                  stress_share=round(r['sim']['stress'] / r['sim']['allowed'], 2) if 'sim' in r else None,
                                  bends_mm=round(r['sim']['bend'], 2) if 'sim' in r else None))
                if r['passed']:
                    break
            runs.append(dict(request=name, title=spec['title'], kg=spec['kg'], material=MATERIALS[spec['material']]['name'], language=language, run=int(seed),
                             right=tries[-1]['right'], tries=tries))
out = dict(what='Real results of the sealed test, measured again with the later shape checks, misses included. stress_share: highest stress as a share of what is allowed (above 1 is too weak).',
           right_first_try=sum(r['tries'][0]['right'] for r in runs), right_with_loop=sum(r['right'] for r in runs), runs_in_total=len(runs), runs=runs)
(HERE / 'handoff/demo.json').write_text(json.dumps(out, indent=1), 'utf8')
print({k: v for k, v in out.items() if k != 'runs'})

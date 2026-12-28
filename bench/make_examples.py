"""Copies real tries out of the saved runs into the app.  python -m bench.make_examples sealed cadquery hook-15kg/1 lift-300kg/2 ..."""
import json, shutil, sys

from maker import ask
from app import about, summary
from bench.run import HERE, requests

which, language, *wanted = sys.argv[1:]
specs, place, out = requests(which), HERE / 'app/examples', []
shutil.rmtree(place, ignore_errors=True)
for w in wanted:
    name, seed = w.split('/')
    tries, folder = [], HERE / 'results' / which / language / name / seed
    for label in ('first', 'loop-1', 'loop-2', 'loop-3'):
        if not (folder / f'{label}.json').exists():
            break
        r = json.loads((folder / f'{label}.json').read_text('utf8'))
        mine = place / f'{name}-{seed}' / str(len(tries) + 1)
        mine.mkdir(parents=True)
        for f in ('view.json', 'part.step', 'part.stl'):
            made = HERE / 'work/jobs/results' / which / language / name / seed / label / f
            if made.exists():
                shutil.copy(made, mine / f)
        tries.append(dict(summary(r['report']), code=ask.program(r['code'], language), files=f'/examples/{name}-{seed}/{len(tries) + 1}/'))
        if r['report']['passed']:
            break
    out.append(dict(id=name, about=about(specs[name]), tries=tries))
(place / 'list.json').write_text(json.dumps(out))
print(len(out), 'examples', round(sum(f.stat().st_size for f in place.rglob('*') if f.is_file()) / 1e6, 1), 'MB')

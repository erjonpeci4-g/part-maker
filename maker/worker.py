"""A grader that stays open, so the slow imports happen once. Reads folder names, one per line; answers "done" after each."""
import json, sys, traceback
from pathlib import Path

from maker import geometry, simulate  # noqa: F401  (loaded early on purpose)
from maker.grade import grade

print('ready', flush=True)
for line in sys.stdin:
    folder = Path(line.strip())
    try:
        report = grade(folder, json.loads((folder / 'spec.json').read_text('utf8')))
    except Exception as e:
        report = dict(passed=False, broken=True, checks=dict(solid=dict(ok=False, problems=[f'the grader could not measure this part: {e}'[:300]])),
                      trace=traceback.format_exc()[-1500:])
    (folder / 'report.json').write_text(json.dumps(report, indent=1))
    for junk in folder.glob('part.*'):
        if junk.suffix not in ('.step', '.stl'):
            junk.unlink()
    for junk in ('spooles.out',):
        (folder / junk).unlink(missing_ok=True)
    print('done', flush=True)

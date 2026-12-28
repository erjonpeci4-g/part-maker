"""A grader that stays open, so the slow imports happen once. Reads folder names, one per line; answers "done" after each."""
import json, os, sys, traceback
from pathlib import Path

from maker import geometry, simulate  # noqa: F401  (loaded early on purpose)
from maker.grade import grade

say = os.fdopen(os.dup(1), 'w')  # the tools may print too; only our own answers go out
os.dup2(os.open(os.devnull, os.O_WRONLY), 1)
print('ready', file=say, flush=True)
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
    print('done', file=say, flush=True)

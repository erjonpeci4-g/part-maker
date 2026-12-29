"""Builds dist/part-maker.zip with what someone needs to run the app.  python make_zip.py"""
import zipfile
from pathlib import Path

HERE = Path(__file__).parent
KEEP = ['start.py', 'app.py', 'README.md', 'EXPLAIN.md', 'PLAN.md', 'SKILLS.md', 'data/requests.json', *(p for d in ('app', 'maker', 'docker', 'bench', 'tests') for p in sorted((HERE / d).rglob('*')))]

out = HERE / 'dist/part-maker.zip'
out.parent.mkdir(exist_ok=True)
with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
    for p in KEEP:
        p = HERE / p
        if p.is_file() and '__pycache__' not in p.parts and p.suffix not in ('.log', '.pyc'):
            z.write(p, 'part-maker/' + p.relative_to(HERE).as_posix())
print(out, f'{out.stat().st_size / 2**20:.1f} MB')

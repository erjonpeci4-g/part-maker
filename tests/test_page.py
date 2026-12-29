"""Really clicks every control of the page in Chrome, at three desktop sizes and phone size. Skipped without Chrome or Node 22."""
import shutil, subprocess, sys, time, urllib.request
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent.parent
URL = 'http://127.0.0.1:8042'


def up():
    try:
        return b'Part Maker' in urllib.request.urlopen(URL, timeout=2).read()
    except OSError:
        return False


@pytest.mark.skipif(not shutil.which('node'), reason='needs Node')
def test_every_control_can_be_clicked():
    app = None if up() else subprocess.Popen([sys.executable, '-X', 'utf8', HERE / 'app.py'], cwd=HERE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(40):
            if up():
                break
            time.sleep(.25)
        r = subprocess.run(['node', HERE / 'tests/page_check.mjs', URL], capture_output=True, text=True, timeout=600)
    finally:
        if app:
            app.terminate()
            app.wait()
    if r.returncode == 3 or 'WebSocket is not defined' in r.stdout:
        pytest.skip('needs Chrome and Node 22')
    assert r.stdout.strip() == 'ok', r.stdout + r.stderr

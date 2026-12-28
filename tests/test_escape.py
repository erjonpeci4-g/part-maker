"""Programs that misbehave on purpose, through the real containers.  python -m pytest tests/test_escape.py   (needs Docker)"""
import pytest

from bench.run import requests
from maker.families import reference
from maker.sandbox import HERE, Workshop, ready

pytestmark = pytest.mark.skipif(bool(ready()), reason='Docker is not running')


@pytest.fixture(scope='module')
def shop():
    w = Workshop(HERE / 'work/test-jobs')
    yield w
    w.close()


def said(shop, code, language='cadquery', spec=requests()['strap-500kg']):
    r = shop.make_and_grade(HERE / 'work/test-jobs/one', code, language, spec)
    return r['passed'], ' '.join(p for c in r['checks'].values() for p in c['problems'])


@pytest.mark.parametrize('code, expected', [
    ('import urllib.request as u\nu.urlopen("http://1.1.1.1", timeout=5)\n', 'unreachable'),
    ('a = [bytearray(10 ** 8) for _ in range(100)]\n', 'MemoryError'),
    ('import os\nos._exit(0)\n', 'crashed'),
    ('open("/work/maker/grade.py", "w")\n', 'Read-only'),
    ('open("/proc/1/mem", "rb").read(1)\n', 'Permission denied'),
    ('import os\nraise ValueError(os.path.exists("/jobs"))\n', 'False'),
])
def test_it_stays_inside(shop, code, expected):
    passed, why = said(shop, code)
    assert not passed and expected in why


def test_nothing_is_left_for_the_next_program(shop):
    said(shop, 'import os, time\nopen("/tmp/note", "w").write("cheat")\nif os.fork() == 0:\n    os.setsid()\n    time.sleep(999)\n')
    _, why = said(shop, 'import os\nraise ValueError((os.path.exists("/tmp/note"), len([p for p in os.listdir("/proc") if p.isdigit()])))\n')
    assert '(False, 2)' in why  # only the builder and this program


def test_a_good_part_still_passes_afterwards(shop):
    s = requests()['strap-500kg']
    assert said(shop, reference(s, 'cq'))[0]
    assert said(shop, reference(s, 'scad'), 'openscad')[0]

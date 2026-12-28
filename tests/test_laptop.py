"""Fast checks that need no container.  python -m pytest tests/test_laptop.py"""
import json, re
from pathlib import Path

import pytest

from maker import ask, understand
from maker.families import FAMILIES, make, reference, request_text
from maker.loop import content, without_strength

HERE = Path(__file__).resolve().parent.parent
ROWS = json.loads((HERE / 'data/requests.json').read_text('utf8'))


def test_the_sealed_kinds_never_appear_in_practice():
    kinds = {s: {r['family'] for r in ROWS if FAMILIES[r['family']]['split'] == s} for s in ('practice', 'sealed')}
    assert not kinds['practice'] & kinds['sealed']
    assert len([r for r in ROWS if FAMILIES[r['family']]['split'] == 'sealed']) == 20 and len(ROWS) == 30


def test_the_prompt_never_gives_the_answer():
    for r in ROWS:
        text = request_text(make(r['family'], r['params']))
        assert 'reference' not in text.lower() and str(r['params']['ref']) not in text
    prompt = ' '.join(ask.HOW.values())
    for word in ('bracket', 'hook', 'lever', 'post', 'fork', 'strap', 'bridge', 'lift'):
        assert word not in prompt.lower()


def test_references_exist_in_both_languages():
    for r in ROWS:
        s = make(r['family'], r['params'])
        compile(reference(s, 'cq'), 'x', 'exec')
        assert reference(s, 'scad').count('cylinder') >= len(s['holes'])


def test_code_is_taken_out_of_the_answer():
    assert ask.code_in('# thick\n```python\na = 1\n```\nbye') == 'a = 1\n'
    assert ask.code_in('```openscad\ncube(1);') == 'cube(1);\n'
    assert ask.code_in('cube(1);') == 'cube(1);\n'
    assert ask.code_in('Make it 12 mm thick, so x from 0 to 12.') == ''


def report(**failed):
    names = ('runs', 'solid', 'size', 'holes', 'shape', 'weight', 'strength', 'stiffness')
    return dict(passed=not failed, weight=10, checks={n: dict(ok=n not in failed, problems=[failed[n]] if n in failed else []) for n in names},
                sim=dict(stress=100, allowed=50))


def test_the_shape_only_control_never_sees_the_simulation():
    r = report(strength='the highest stress is 100 N/mm2')
    assert 'stress' in ask.findings(r)
    assert 'stress' not in ask.findings(without_strength(r)) and 'strength' not in ask.findings(without_strength(r))
    assert content(r, 'shape') and not content(r, 'loop')
    assert not content(report(weight='too heavy'), 'shape')


@pytest.mark.parametrize('kind', understand.KINDS)
def test_every_kind_works_from_its_usual_sizes(kind):
    s = understand.spec_from(dict(kind=kind))
    text = request_text(s)
    assert 'None' not in text and 'Weight' not in text
    for h in s['holes']:  # every hole lies inside the part
        for a, v in zip([a for a in 'xyz' if a != h['axis']], h['at']):
            lo, hi = s['size'][a]
            assert lo + h['d'] / 2 < v < hi - h['d'] / 2, (h, a)


@pytest.mark.parametrize('form', [dict(kind='none'), dict(kind='bar', kg=99999), dict(kind='bar', length=5), dict(kind='strap', hole=30, width=40)])
def test_silly_requests_are_refused(form):
    with pytest.raises(ValueError):
        understand.spec_from(form)

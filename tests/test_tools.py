"""Slower checks that run inside the container (python start.py --test): the simulation against the textbook, and the grader."""
import tempfile
from pathlib import Path

import numpy as np
import pytest

from bench.textbook import cantilever, plate
from bench.wrong_parts import cases, run
from maker.families import make
from bench.run import requests


def test_cantilever():
    r = cantilever(4)
    assert abs(r['bend'] / r['bend_textbook'] - 1) < .02 and abs(r['stress'] / r['stress_textbook'] - 1) < .02


def test_plate_with_a_hole():
    r = plate(5)
    assert abs(r['stress'] / r['stress_textbook'] - 1) < .03


@pytest.mark.parametrize('name', ['bracket-20kg', 'fork-60kg', 'post-8kg'])
def test_grader(name):
    # made too thin, the cheeks of a fork are narrower than their pin hole and come apart: 'not one piece' is then right too
    spec = requests()[name]
    for case, (language, code, must) in cases(spec).items():
        r = run(language, code, spec)
        failed = [k for k, c in r['checks'].items() if not c['ok']]
        assert (r['passed'] if must is None else any(k in failed for k in [*must, *(['solid'] if case == 'too thin' else [])])), (case, failed)


def test_a_post_bends_like_the_formula_says():
    """An independent check of the whole chain: a round post, sideways force, stress = 32 M / (pi d^3)."""
    from maker.families import reference
    spec = requests()['post-20kg']
    r = run('cadquery', reference(spec, 'cq'), spec)['sim']
    d, foot = spec['ref']['post'], spec['ref']['foot']
    arm = spec['params']['height'] - 7.5 - foot - 2
    hand = 32 * spec['kg'] * 9.81 * arm / (np.pi * d ** 3)
    assert hand * .95 < r['stress'] < hand * 1.6

"""Slower checks that run inside the container (python start.py --test): the simulation against the textbook, and the grader."""
import tempfile
from pathlib import Path

import numpy as np
import pytest

from bench.textbook import cantilever, plate
from bench.wrong_parts import cases, own, run
from maker import geometry
from maker.build import main
from maker.families import hole_rods, program, reference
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


@pytest.mark.parametrize('name', list(requests()))
def test_every_sentence_is_measured(name):
    """The good part has the right shape, and each part that breaks one sentence of its request has not. Without the simulation."""
    spec = requests()[name]

    def shape(code):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'code.py').write_text(code)
            main(Path(d))
            solids = geometry.load(Path(d))
            assert len(solids) == 1
            return geometry.check_shape(geometry.Mesh(solids[0]), spec)
    assert shape(reference(spec, 'cq')) == []
    for case, (solids, cuts) in own(spec).items():
        assert shape(program('cq', solids, cuts + hole_rods('cq', spec))), case


def test_a_post_bends_like_the_formula_says():
    """An independent check of the whole chain: a round post, sideways force, stress = 32 M / (pi d^3)."""
    spec = requests()['post-20kg']
    r = run('cadquery', reference(spec, 'cq'), spec)['sim']
    d, foot = spec['ref']['post'], spec['ref']['foot']
    arm = spec['params']['height'] - 7.5 - foot - 2
    hand = 32 * spec['kg'] * 9.81 * arm / (np.pi * d ** 3)
    assert hand * .95 < r['stress'] < hand * 1.6

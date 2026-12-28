"""Before trusting the simulation: does it give the answers in the textbook?

python -m bench.textbook [cantilever|plate|spring]   (inside the container)
1. A bar fixed at one end and pushed down at the other: how far it bends and how stressed it is halfway.
2. A wide plate with a small round hole, pulled at both ends: the stress next to the hole is about 3 times higher.
Each one is solved on three meshes, so it also shows that a finer mesh does not change the answer.
"""
import json, sys, tempfile
from pathlib import Path

import cadquery as cq
import numpy as np

from maker.materials import MATERIALS
from maker.simulate import mesh, solve, spread, von_mises

STEEL = MATERIALS['steel']


def run(solid, size, fixed, loaded, force):
    with tempfile.TemporaryDirectory() as d:
        solid.exportBrep(d + '/part.brep')
        xyz, tets, tris = mesh(Path(d) / 'part.brep', size)
        force = np.array(force, float)
        return xyz, tris, *solve(d, xyz, tets, STEEL, fixed(xyz), spread(xyz, tris[loaded(xyz[tris[:, :3]].mean(1))], force))


def cantilever(size, L=100., b=10., h=10., F=500.):
    def fixed(p):  # held at x = 0, but free to get thinner there, as the textbook assumes
        end = np.flatnonzero(p[:, 0] < 1e-6)
        mid_y, mid_z = end[np.abs(p[end, 1]) < 1e-3], end[np.abs(p[end, 2]) < 1e-3]
        return {1: end, 2: mid_y if len(mid_y) else end[:1], 3: mid_z if len(mid_z) else end[:1]}
    bar = cq.Workplane('YZ').rect(b, h).extrude(L)
    # Lines through the middle of the end face, so there are nodes to hold there.
    bar = bar.union(cq.Workplane('YZ').rect(b / 2, h / 2, centered=False).extrude(L), clean=False).val()
    xyz, _, move, s = run(bar, size, fixed, lambda m: m[:, 0] > L - 1e-6, (0, 0, -F))
    I, G = b * h ** 3 / 12, STEEL['E'] / 2 / (1 + STEEL['nu'])
    bend = F * L ** 3 / 3 / STEEL['E'] / I + F * L / (5 / 6 * G * b * h)  # bending plus shear (Timoshenko)
    half = (np.abs(xyz[:, 0] - L / 2) < size) & (xyz[:, 2] > h / 2 - 1e-6)
    want = F * (L - xyz[half, 0]) * (h / 2) / I
    tip = np.abs(xyz[:, 0] - L) < 1e-6
    return dict(nodes=len(xyz), bend=-move[tip, 2].mean(), bend_textbook=bend,
                stress=float((s[half, 0] / want).mean() * F * (L / 2) * (h / 2) / I), stress_textbook=F * (L / 2) * (h / 2) / I)


def plate(size, W=100., L=200., d=10., t=4., pull=50.):
    """A quarter of the plate, cut along its two lines of symmetry."""
    q = cq.Workplane('XY').box(L / 2, W / 2, t, centered=False).cut(cq.Workplane('XY').circle(d / 2).extrude(t)).val()
    fixed = lambda p: {1: np.flatnonzero(p[:, 0] < 1e-6), 2: np.flatnonzero(p[:, 1] < 1e-6), 3: np.flatnonzero((p[:, 2] < 1e-6) & (p[:, 0] < 1e-6))}
    xyz, _, move, s = run(q, size, fixed, lambda m: m[:, 0] > L / 2 - 1e-6, (pull * W / 2 * t, 0, 0))
    r = d / W
    k = 3 - 3.14 * r + 3.667 * r ** 2 - 1.527 * r ** 3  # Heywood/Peterson, on the stress in what is left beside the hole
    edge = (np.hypot(xyz[:, 0], xyz[:, 1] - d / 2) < 1e-6)
    return dict(nodes=len(xyz), stress=float(s[edge, 0].mean()), stress_textbook=k * pull / (1 - r))


if __name__ == '__main__':
    out = dict(cantilever=lambda: [cantilever(s) for s in (6, 4, 2.5)], plate=lambda: [plate(s) for s in (8, 5, 3)])
    out = {k: f() for k, f in out.items() if len(sys.argv) < 2 or sys.argv[1] == k}
    for name, rows in out.items():
        for r in rows:
            print(name, r['nodes'], 'nodes', *(f'{k}: {r[k]:.4g} (textbook {r[k + "_textbook"]:.4g}, {100 * (r[k] / r[k + "_textbook"] - 1):+.1f}%)'
                                               for k in ('bend', 'stress') if k in r))
    print(json.dumps(out))

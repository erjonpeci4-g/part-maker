"""Step 2, in a second container that never runs the model's program: measure the saved part and give a verdict.

python -m maker.grade <folder>     folder has spec.json and the output of build.py, gets report.json (and view.json, part.step, part.stl)

Checks, in order: runs, solid, size, holes, shape, weight, strength, stiffness. A part passes only if all of them pass.
"""
import json, sys, time
from pathlib import Path

import numpy as np

from maker.materials import MATERIALS

ORDER = ['runs', 'solid', 'size', 'holes', 'shape', 'weight', 'strength', 'stiffness']


def grade(folder, spec, finer=1.0, view=True, always_simulate=False):
    folder, checks, t = Path(folder), {}, time.time()
    report = dict(passed=False, checks=checks)

    def note(name, problems):
        checks[name] = dict(ok=not problems, problems=problems)
        return not problems

    build = json.loads((folder / 'build.json').read_text()) if (folder / 'build.json').exists() else dict(ok=False, error='it ran out of time or memory')
    if not note('runs', [] if build['ok'] else [build['error']]):
        return report

    from maker import geometry
    try:
        solids = geometry.load(folder)
    except Exception as e:
        note('solid', [str(e)[:300]])
        return report
    if len(solids) != 1:
        note('solid', [f'the part is in {len(solids)} separate pieces, it must be one connected body' if solids else 'the part is empty'])
        if view and solids:  # show the gaps
            plain_view(folder, [geometry.Mesh(x) for x in solids])
        return report
    solid, material = solids[0], MATERIALS[spec['material']]
    if not note('solid', [] if solid.isValid() and solid.Volume() > 0 else ['the body is broken (its surfaces do not close properly)']):
        return report

    skin = geometry.Mesh(solid)
    box = solid.BoundingBox()
    note('size', geometry.check_size(box, spec))
    note('holes', geometry.check_holes(skin, spec))
    note('shape', geometry.check_shape(skin, spec))
    grams = solid.Volume() * material['density'] * 1000
    report.update(weight=round(grams, 2), volume=round(solid.Volume(), 1),
                  box=[[round(getattr(box, a + e), 2) for e in ('min', 'max')] for a in 'xyz'])
    note('weight', [] if not spec['weight'] or grams <= spec['weight'] * 1.005 else [f'it weighs {grams:.1f} g, but may weigh {spec["weight"]:g} g at most'])
    if view:
        import cadquery as cq
        cq.exporters.export(cq.Workplane(obj=solid), str(folder / 'part.step'))
        cq.exporters.export(cq.Workplane(obj=solid), str(folder / 'part.stl'))

    # A wrong shape is not simulated for the verdict: the load and the screws might not even touch it.
    if always_simulate or all(checks[c]['ok'] for c in ('size', 'holes', 'shape')):
        from maker.simulate import simulate
        try:
            sim, drawing = simulate(folder, solid, spec, material, finer)
        except Exception as e:
            note('strength', [f'the strength could not be calculated: {str(e)[:200]}'])
            return report
        allowed = material['yield_'] / spec['safety']
        report['sim'] = dict(sim, allowed=allowed, factor=material['yield_'] / sim['stress'])
        spot = ', '.join(f'{a} = {v:g}' for a, v in zip('xyz', sim['at']))
        note('strength', [] if sim['stress'] <= allowed else
             [f'the highest stress is {sim["stress"]:.0f} N/mm2 (at {spot}), but only {allowed:.0f} is allowed, so it is {sim["stress"] / allowed:.2f} times too high'])
        note('stiffness', [] if not spec['bend'] or sim['bend'] <= spec['bend'] else
             [f'it bends {sim["bend"]:.2f} mm, but may bend {spec["bend"]:g} mm at most'])
        if view:
            write_view(folder / 'view.json', *drawing, allowed)
    elif view:
        plain_view(folder, [skin])
    report['passed'] = all(checks.get(c, {}).get('ok', False) for c in ORDER)
    report['seconds'] = round(time.time() - t, 1)
    return report


def plain_view(folder, skins):
    """The shape alone, for parts that were not simulated."""
    start = np.cumsum([0] + [len(x.v) for x in skins])
    points = [x.v for x in skins]
    if len(points) > 1:  # separate pieces are drawn pulled apart, because many gaps are only 1 mm
        middle = lambda v: (v.min(0) + v.max(0)) / 2
        every = np.concatenate(points)
        points = [v + .25 * (middle(v) - middle(every)) for v in points]
    used = dict(v=np.round(np.concatenate(points), 2).ravel().tolist(), t=np.concatenate([x.t + n for x, n in zip(skins, start)]).ravel().tolist())
    (folder / 'view.json').write_text(json.dumps(used, separators=(',', ':')))


def write_view(path, xyz, tris, out, move, stress, far, allowed):
    """The skin for the 3D page: corner points, triangles, how far each point moves, and stress as a share of what is allowed.
    Points right at a sharp corner or a screw take the value of their nearest counted neighbour, as the verdict ignores them."""
    from scipy.spatial import cKDTree
    a, b, c = (xyz[tris[:, k]] for k in range(3))
    flip = (np.cross(b - a, c - a) * out).sum(1) < 0
    corners = tris[:, :3].copy()
    corners[flip] = corners[flip][:, [0, 2, 1]]
    keep, new = np.unique(corners, return_inverse=True)
    skin = np.unique(tris)
    counted = skin[far[skin]]
    shown = stress[keep].copy()
    if len(counted):
        near = counted[cKDTree(xyz[counted]).query(xyz[keep])[1]]
        shown = np.where(far[keep], shown, np.minimum(shown, stress[near]))
    path.write_text(json.dumps(dict(v=np.round(xyz[keep], 2).ravel().tolist(), t=new.reshape(-1).tolist(),
                                    m=[float(f'{x:.3g}') for x in move[keep].ravel()], s=np.round(shown / allowed, 3).tolist()),
                               separators=(',', ':')))


if __name__ == '__main__':
    where = Path(sys.argv[1])
    result = grade(where, json.loads((where / 'spec.json').read_text('utf8')))
    (where / 'report.json').write_text(json.dumps(result, indent=1))

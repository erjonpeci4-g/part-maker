"""Is it round where the request says round? Hooks (peg), levers (hub and end) and posts (foot and post).

Added after the sealed test was scored: the grader had passed square feet. PLAN.md tells the story.
"""
import numpy as np


def round_places(spec):
    """(what, axis, centre, diameter or None if it may be chosen, side of the centre to look at, where along the axis)"""
    p = spec['params']
    if spec['family'] == 'post':
        return [('foot', 'z', (0, 0), p['foot'], 0, None), ('post', 'z', (0, 0), None, 0, (p['height'] - 13, p['height'] - 3))]
    if spec['family'] == 'peg_hook':
        return [('peg', 'x', (0, 0), None, 0, (p['reach'] - 13, p['reach'] - 3))]
    if spec['family'] == 'lever':
        return [('hub', 'z', (0, 0), p['hub'], -1, None), ('far end', 'z', (p['distance'], 0), p['end'], 1, None)]
    return []


def check_round(mesh, spec):
    problems = []
    for what, axis, at, d, side, along in round_places(spec):
        if d:  # just outside the circle there must be nothing, just inside it there must be material
            turn = np.arange(48) * 2 * np.pi / 48 + .06
            if side:
                turn = turn[np.cos(turn) * side > .1]
            circle = lambda r: np.c_[at[0] + r * np.cos(turn), at[1] + r * np.sin(turn)]
            outside = np.mean([len(x) > 0 for x in mesh.through(axis, circle(d / 2 + .5))])
            inside = np.mean([len(x) > 0 for x in mesh.through(axis, circle(d / 2 - .5))])
            if outside > .05 or inside < .9:
                problems.append(f'the {what} must be round with diameter {d:g}, but its outline is not that circle')
        else:  # slices through the bar must have the widths of a circle
            for place in along:
                line = lambda t: mesh.through('y', [(at[0] + t, place) if axis == 'z' else (place, at[1] + t)])[0]
                middle = line(0)
                if not len(middle):
                    problems.append(f'the {what} is not where it must be')
                    break
                r = (middle[-1, 1] - middle[0, 0]) / 2
                widths = [(x[-1, 1] - x[0, 0]) / (2 * r) if len(x) else 0 for x in (line(t * r) for t in (-.9, -.6, .6, .9))]
                if max(abs(w - (1 - t * t) ** .5) for w, t in zip(widths, (-.9, -.6, .6, .9))) > .12:
                    problems.append(f'the {what} must be round, but it is not')
                    break
    return problems

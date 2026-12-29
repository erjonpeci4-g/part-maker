"""Does the part look like its sentences? Compares the whole volume of the part with the shape the request describes.

The request fixes everything except a few thicknesses and widths. Those are read off the part itself. With them the asked
shape is complete, piece by piece, and every spot of the part can be checked: is there material where a piece must be,
and nothing where no piece was asked for? Spots closer than 0.5 mm to a surface are left out, so small deviations pass.

Added after an outside check found wrong parts that passed. PLAN.md tells the story.
"""
import numpy as np

NEAR = .5          # mm from a surface that are not judged
MISSING = .015     # share of one piece that may be missing (a small rounded corner)
EXTRA = .015       # extra material next to a piece, as a share of that piece (a rounded inner corner)


class NotThere(Exception):
    pass


class Block:
    def __init__(self, name, x, y, z):
        self.name, self.lo, self.hi = name, np.array([x[0], y[0], z[0]], float), np.array([x[1], y[1], z[1]], float)

    def far(self, p):
        """Distance to the surface, negative inside."""
        return np.maximum(self.lo - p, p - self.hi).max(1)


class Rod:
    def __init__(self, name, axis, d, at, lo=-1e6, hi=1e6):
        self.name, self.k, self.r, self.at, self.lo, self.hi = name, 'xyz'.index(axis), d / 2, at, lo, hi

    def far(self, p):
        i, j = [a for a in range(3) if a != self.k]
        side = np.hypot(p[:, i] - self.at[0], p[:, j] - self.at[1]) - self.r
        return np.maximum(side, np.maximum(self.lo - p[:, self.k], p[:, self.k] - self.hi))


def ends(mesh, spec, name, axis, a, b, within=(-1e9, 1e9)):
    """Where the part typically starts and ends along `axis`, on lines spread over a and b (ranges in the other two axes)."""
    points = np.array([(u, v) for u in np.linspace(*a, 7) for v in np.linspace(*b, 7)])
    for h in spec['holes']:
        if h['axis'] == axis:
            points = points[np.hypot(points[:, 0] - h['at'][0], points[:, 1] - h['at'][1]) > h['d'] / 2 + 1]
    got = [x[(x[:, 1] > within[0]) & (x[:, 0] < within[1])] for x in mesh.through(axis, points)]
    got = [(x[0, 0], x[-1, 1]) for x in got if len(x)]
    if len(got) < max(1, len(points) / 2):
        raise NotThere(f'the {name} is not where it must be')
    return np.median(got, 0)


def asked(mesh, spec):
    """The pieces the request describes, with the free sizes read off this part, and broken limits."""
    p, X, Y, Z = spec['params'], *(spec['size'][a] for a in 'xyz')
    f = spec['family']
    see = lambda *a, **k: ends(mesh, spec, *a, **k)
    top = mesh.v[:, 2].max()
    if f in ('strap', 'bar', 'ceiling_plate'):
        return [Block({'strap': 'strap', 'bar': 'bar', 'ceiling_plate': 'plate'}[f], X, Y, (0, top))], []
    if f == 'wall_bracket':
        L, H = X[1], Z[1]
        plate = see('back plate', 'x', (.8 * Y[0], .8 * Y[1]), (.05 * H, .5 * H))[1]
        arm = see('arm', 'z', (.6 * L, .97 * L), (.8 * Y[0], .8 * Y[1]))[0]
        return [Block('back plate', (0, plate), Y, Z), Block('arm', X, Y, (arm, H))], []
    if f == 'peg_hook':
        L = X[1]
        plate = see('wall plate', 'x', (.9 * Y[0], .9 * Y[1]), (.92 * Z[0], .92 * Z[1]))[1]
        a, b = see('peg', 'y', (.6 * L, .97 * L), (-.1, .1))
        return [Block('wall plate', (0, plate), Y, Z), Rod('peg', 'x', b - a, (0, 0), 0, L)], []
    if f == 'lifting_eye':
        H = Z[1]
        plate = see('base plate', 'z', (.95 * X[0], .95 * X[1]), (.95 * Y[0], .95 * Y[1]))[1]
        a, b = see('tab', 'x', (-.2, .2), (.5 * H, .97 * H))
        c, d = see('tab', 'y', (-.4 * (b - a), .4 * (b - a)), (.5 * H, .97 * H))
        return [Block('base plate', X, Y, (0, plate)), Block('tab', ((a - b) / 2, (b - a) / 2), ((c - d) / 2, (d - c) / 2), (0, H))], []
    if f == 'lever':
        C, D1, D2 = p['distance'], p['hub'], p['end']
        lo, hi = min(D1 / 2 + 2, .5 * C), max(C - D2 / 2 - 2, .5 * C)
        a, b = see('arm', 'y', (lo, hi), (.2 * top, .8 * top))
        wide = [f'the arm is {b - a:.1f} mm wide, but may not be wider than the hub ({D1:g} mm)'] if b - a > D1 + 1 else []
        return [Rod('hub', 'z', D1, (0, 0), 0, top), Rod('round end', 'z', D2, (C, 0), 0, top), Block('arm', (0, C), (a, b), (0, top))], wide
    if f == 'post':
        R, H = p['foot'] / 2, p['height']
        foot = np.median([see('foot', 'z', a, b)[1] for a, b in (((.75 * R, .95 * R), (-.2 * R, .2 * R)), ((-.95 * R, -.75 * R), (-.2 * R, .2 * R)),
                                                                 ((-.2 * R, .2 * R), (.75 * R, .95 * R)), ((-.2 * R, .2 * R), (-.95 * R, -.75 * R)))])
        a, b = see('post', 'y', (-.1, .1), (.5 * H, .97 * H))
        return [Rod('foot', 'z', 2 * R, (0, 0), 0, foot), Rod('post', 'z', b - a, (0, 0), 0, H)], []
    if f == 'pipe_bridge':
        g, H, hi, L = p['gap'] / 2, p['height'], p['gap_height'], p['length'] / 2
        side = (.8 * Y[0], .8 * Y[1])
        over = see('top', 'z', (-.8 * g, .8 * g), side)[0]
        t0, t1 = see('top', 'x', side, (over + .3 * (H - over), H - .3 * (H - over)))
        l0, l1 = see('left wall', 'x', side, (.6 * hi, .95 * hi), within=(-1e9, 0))
        r0, r1 = see('right wall', 'x', side, (.6 * hi, .95 * hi), within=(0, 1e9))
        left = see('left foot', 'z', (-.98 * L, -L + .3 * (L - g)), side)[1]
        right = see('right foot', 'z', (L - .3 * (L - g), .98 * L), side)[1]
        return [Block('left foot', (-L, l1), Y, (0, left)), Block('right foot', (r0, L), Y, (0, right)),
                Block('left wall', (l0, l1), Y, (0, H)), Block('right wall', (r0, r1), Y, (0, H)),
                Block('top', (min(t0, -g), max(t1, g)), Y, (over, H))], []
    if f == 'step_bracket':
        F, L, H = p['foot'], p['length'], p['height']
        side = (.8 * Y[0], .8 * Y[1])
        foot = see('foot', 'z', (.03 * F, .5 * F), side)[1]
        a, b = see('wall', 'x', side, (.4 * H, .6 * H))
        shelf = see('shelf', 'z', (F + .3 * (L - F), .98 * L), side)[0]
        return [Block('foot', (0, F), Y, (0, foot)), Block('wall', (F - (b - a), F), Y, (0, H)), Block('shelf', (F - (b - a), L), Y, (shelf, H))], []
    if f == 'fork':
        W, g, H, L = p['width'] / 2, p['gap'] / 2, p['height'], p['length'] / 2
        base = np.median([see('base plate', 'z', a, (.95 * Y[0], .95 * Y[1]))[1] for a in ((-.98 * L, -.7 * L), (.7 * L, .98 * L))])
        out = [Block('base plate', X, Y, (0, base))]
        for name, y in (('first cheek', (-W, -g)), ('second cheek', (g, W))):
            m = sum(y) / 2
            a, b = see(name, 'x', (m - .2, m + .2), (.5 * H, .97 * H))
            out.append(Block(name, ((a - b) / 2, (b - a) / 2), y, (0, H)))
        return out, [f'the base plate is {base:.1f} mm thick, but may be {p["max_base"]:g} mm at most'] if base > p['max_base'] + NEAR else []
    raise ValueError(f)


def check_pieces(mesh, spec):
    try:
        pieces, problems = asked(mesh, spec)
    except NotThere as e:
        return [str(e)]
    lo, hi = mesh.v.min(0), mesh.v.max(0)
    step = max(1., ((hi[0] - lo[0]) * (hi[1] - lo[1]) / 6000) ** .5)
    x, y = (np.arange(lo[i] + .3, hi[i], step) for i in (0, 1))
    z = np.linspace(lo[2] + .05, hi[2] - .05, int(min(120, max(12, (hi[2] - lo[2]) / .75))))
    flat = np.array([(a, b) for a in x for b in y])
    filled = np.array([((s[:, :1] < z) & (z < s[:, 1:])).any(0) if len(s) else np.zeros(len(z), bool) for s in mesh.through('z', flat)]).ravel()
    spots = np.c_[np.repeat(flat, len(z), 0), np.tile(z, len(flat))]
    cut = np.min([Rod('', h['axis'], h['d'], h['at']).far(spots) for h in spec['holes']] or [np.full(len(spots), 1e6)], 0)
    far = np.array([p.far(spots) for p in pieces])
    for p, d in zip(pieces, far):
        must = (d < -NEAR) & (cut > NEAR)
        if must.any() and (share := (must & ~filled).sum() / must.sum()) > MISSING:  # thinner than 1 mm: left to the strength check
            problems.append(f'the {p.name} is not complete: {100 * share:.0f}% of the material that must be there is missing')
    extra = (far.min(0) > NEAR) & filled
    size, near = [(d < -NEAR).sum() for d in far], far.argmin(0)
    if any((extra & (near == i)).sum() > EXTRA * size[i] for i in range(len(pieces))):
        at = np.median(spots[extra], 0)
        problems.append('there is material where no piece was asked for, around ' + ', '.join(f'{a} = {v:.0f}' for a, v in zip('xyz', at)))
    return problems

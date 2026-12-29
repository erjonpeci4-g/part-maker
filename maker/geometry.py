"""Turns either program's output into the same kind of solid, and measures it.

CadQuery gives exact surfaces, OpenSCAD gives triangles. The triangles are sewn back into flat faces, so both
go through the same checks and the same simulation. Holes, flat places and empty spaces are measured by shooting
straight lines through the part and noting where each one goes in and out.
"""
import cadquery as cq
import numpy as np
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeSolid, BRepBuilderAPI_Sewing
from OCP.gp import gp_Pnt
from OCP.TopAbs import TopAbs_SHELL
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

from maker.pieces import check_pieces
from maker.roundness import check_round


def solid_from_stl(path):
    import trimesh
    m = trimesh.load(path, force='mesh')
    m.merge_vertices()
    if not len(m.faces):
        raise ValueError('the part is empty')
    solids = []
    for piece in m.split(only_watertight=False):
        if not piece.is_watertight:
            raise ValueError('the surface has gaps, so it is not a closed solid')
        sew = BRepBuilderAPI_Sewing(1e-3)
        for a, b, c in piece.triangles:
            wire = BRepBuilderAPI_MakePolygon(gp_Pnt(*map(float, a)), gp_Pnt(*map(float, b)), gp_Pnt(*map(float, c)), True).Wire()
            face = BRepBuilderAPI_MakeFace(wire, True)
            if face.IsDone():
                sew.Add(face.Face())
        sew.Perform()
        walk = TopExp_Explorer(sew.SewedShape(), TopAbs_SHELL)
        while walk.More():
            s = cq.Solid(BRepBuilderAPI_MakeSolid(TopoDS.Shell_s(walk.Current())).Solid())
            solids.append(s if s.Volume() > 0 else cq.Solid(s.wrapped.Reversed()))
            walk.Next()
    return [s.clean() for s in solids]


def load(folder):
    """The solid bodies of the part, with touching or overlapping ones joined."""
    if (folder / 'raw.brep').exists():
        solids = cq.Shape.importBrep(str(folder / 'raw.brep')).Solids()
    else:
        solids = solid_from_stl(folder / 'raw.stl')
    solids = [s for s in solids if abs(s.Volume()) > 1e-6]
    if len(solids) > 1:
        solids = solids[0].fuse(*solids[1:]).clean().Solids()
    return solids


class Mesh:
    """The part's skin as triangles, for shooting lines through it."""

    def __init__(self, solid):
        v, t = solid.tessellate(0.05, 0.1)
        self.v = np.array([p.toTuple() for p in v])
        self.t = np.array(t)

    def through(self, axis, points):
        """For each point (in the other two axes, in x, y, z order): the [in, out] stretches of material along `axis`."""
        k = 'xyz'.index(axis)
        i, j = [a for a in range(3) if a != k]
        p = np.asarray(points, float) + [1.37e-4, 2.71e-4]  # never exactly on an edge between two triangles
        a, b, c = (self.v[self.t[:, n]] for n in range(3))
        d = (b[:, i] - a[:, i]) * (c[:, j] - a[:, j]) - (c[:, i] - a[:, i]) * (b[:, j] - a[:, j])
        ok = np.abs(d) > 1e-12
        a, b, c, d = a[ok], b[ok], c[ok], d[ok]
        out = []
        for x, y in p:
            u = ((x - a[:, i]) * (c[:, j] - a[:, j]) - (c[:, i] - a[:, i]) * (y - a[:, j])) / d
            w = ((b[:, i] - a[:, i]) * (y - a[:, j]) - (x - a[:, i]) * (b[:, j] - a[:, j])) / d
            hit = (u >= 0) & (w >= 0) & (u + w <= 1)
            z = np.sort(a[hit, k] + u[hit] * (b[hit, k] - a[hit, k]) + w[hit] * (c[hit, k] - a[hit, k]))
            z = z[np.append(True, np.diff(z) > 1e-6)] if len(z) else z
            out.append(z[:len(z) // 2 * 2].reshape(-1, 2))
        return out


class Edges:
    """The outer box of a mesh, with the names CadQuery uses."""

    def __init__(self, mesh):
        for a, lo, hi in zip('xyz', mesh.v.min(0), mesh.v.max(0)):
            setattr(self, a + 'min', lo)
            setattr(self, a + 'max', hi)


def ring(at, r, n=24):
    a = np.arange(n) * 2 * np.pi / n + .13
    return np.c_[at[0] + r * np.cos(a), at[1] + r * np.sin(a)]


def grid(a, b, n=14, inset=0.6):
    """Points spread over a rectangle, staying a little inside it."""
    a, b = [np.linspace(lo + inset, hi - inset, n) for lo, hi in (a, b)]
    return np.array([(x, y) for x in a for y in b])


def check_size(box, spec, tol=0.5):
    problems = []
    for a in 'xyz':
        lo, hi = getattr(box, a + 'min'), getattr(box, a + 'max')
        want = spec['size'][a]
        if a in spec['free']:
            if abs(lo - want[0]) > tol or hi > want[1] + tol:
                problems.append(f'along {a} the part covers {lo:.1f} to {hi:.1f}, but it must start at {want[0]:g} and end at {want[1]:g} at most')
        elif abs(lo - want[0]) > tol or abs(hi - want[1]) > tol:
            problems.append(f'along {a} the part covers {lo:.1f} to {hi:.1f}, but it must cover {want[0]:g} to {want[1]:g}')
    return problems


def check_holes(mesh, spec, tol=0.3):
    problems = []
    for h in spec['holes']:
        others = [a for a in 'xyz' if a != h['axis']]
        name = f'{h["what"]} (diameter {h["d"]:g}, along {h["axis"]}, at ' + ', '.join(f'{a} = {v:g}' for a, v in zip(others, h['at'])) + ')'
        r = h['d'] / 2
        inside = mesh.through(h['axis'], np.vstack([[h['at']], ring(h['at'], r * .5), ring(h['at'], r - tol)]))
        blocked = sum(len(x) > 0 for x in inside)
        wall = sum((x[:, 1] - x[:, 0]).sum() > .8 for x in mesh.through(h['axis'], ring(h['at'], r + tol)))
        if blocked == len(inside):
            problems.append(f'the {name} is missing or blocked')
        elif blocked:
            problems.append(f'the {name} is too small, partly blocked or in the wrong place')
        elif wall < 22:  # of 24 lines just outside the hole, nearly all must go through material
            problems.append(f'the {name} is too large, open at the side or in the wrong place')
    return problems


def check_shape(mesh, spec):
    problems, free = [], {a: spec['size'][a] for a in 'xyz'}
    for p in spec['pads']:
        k = 'xyz'.index(p['axis'])
        area = [b for i, b in enumerate(p['box']) if i != k]
        points = grid(*area)
        others = [a for a in 'xyz' if a != p['axis']]
        for h in spec['holes']:  # holes are allowed to go through the flat place
            if h['axis'] == p['axis']:
                points = points[np.hypot(points[:, 0] - h['at'][0], points[:, 1] - h['at'][1]) > h['d'] / 2 + .5]
        good = 0
        for x in mesh.through(p['axis'], points):
            edge = (x.max() if p['side'] > 0 else x.min()) if len(x) else 1e9
            good += abs(edge - p['at']) <= .5
        if good < .92 * len(points):
            problems.append(f'the {p["what"]} must be a full flat face at {p["axis"]} = {p["at"]:g} covering '
                            + ' and '.join(f'{a} from {lo:g} to {hi:g}' for a, (lo, hi) in zip(others, area))
                            + f', but only {100 * good / len(points):.0f}% of it is there')
    for c in spec['clear']:
        lo, hi = c['box'][1]
        hits = 0
        points = grid(c['box'][0], c['box'][2])
        for x in mesh.through('y', points):
            hits += any(b > lo + .5 and a < hi - .5 for a, b in x)
        if hits > .02 * len(points):
            problems.append(f'the {c["what"]} must stay empty, but {100 * hits / len(points):.0f}% of it is filled')
    problems += check_round(mesh, spec)
    if not problems and not check_size(Edges(mesh), spec):  # compare the whole volume, once the outside is right
        problems = check_pieces(mesh, spec)
    return problems

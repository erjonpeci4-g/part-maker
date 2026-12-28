"""The strength check: Gmsh cuts the part into small tetrahedra, CalculiX works out how it bends and where it is stressed.

Sharp inner corners and the edge of a clamp give a stress that grows for ever as the mesh gets finer. That number
means nothing, so the stress is read 2 mm away from them, a common way to read stress near a weld or a corner.
"""
import subprocess
from pathlib import Path

import numpy as np

AWAY = 2.0  # mm from sharp inner corners and clamps
MAX_NODES = 45000


def mesh(brep, size, order=2):
    """Nodes (n, 3), ten-node tetrahedra (m, 10) and six-node surface triangles (k, 6), numbered from 0."""
    import gmsh
    gmsh.initialize(interruptible=False)
    try:
        for k, v in {'General.Terminal': 0, 'General.NumThreads': 1, 'Mesh.MeshSizeMax': size, 'Mesh.MeshSizeMin': size / 6,
                     'Mesh.MeshSizeFromCurvature': 14, 'Mesh.ElementOrder': order, 'Mesh.HighOrderOptimize': 1,
                     'Mesh.RandomSeed': 1, 'Mesh.Algorithm3D': 1, 'Mesh.OptimizeNetgen': 0}.items():
            gmsh.option.setNumber(k, v)
        gmsh.model.occ.importShapes(str(brep))
        gmsh.model.occ.synchronize()
        gmsh.model.mesh.generate(3)
        tags, xyz, _ = gmsh.model.mesh.getNodes()
        where = np.zeros(int(tags.max()) + 1, int)
        where[tags.astype(int)] = np.arange(len(tags))
        tets = where[gmsh.model.mesh.getElementsByType(11)[1].astype(int)].reshape(-1, 10)
        tris = where[gmsh.model.mesh.getElementsByType(9)[1].astype(int)].reshape(-1, 6)
        if not len(tets):
            raise RuntimeError('no elements')
        return xyz.reshape(-1, 3), tets, tris
    finally:
        gmsh.finalize()


def solve(folder, xyz, tets, material, fixed, forces, threads=1, timeout=500):
    """fixed: {direction 1-3: node numbers}; forces: (n, 3) newtons per node. Returns movement (n, 3) and stress (n, 6)."""
    folder = Path(folder)
    with open(folder / 'part.inp', 'w') as f:
        f.write('*NODE, NSET=ALL\n')
        f.writelines(f'{i + 1},{x:.7g},{y:.7g},{z:.7g}\n' for i, (x, y, z) in enumerate(xyz))
        f.write('*ELEMENT, TYPE=C3D10, ELSET=PART\n')
        for i, e in enumerate(tets[:, [0, 1, 2, 3, 4, 5, 6, 7, 9, 8]] + 1):  # Gmsh and CalculiX number the last two differently
            f.write(f'{i + 1},' + ','.join(map(str, e)) + '\n')
        f.write(f'*MATERIAL, NAME=M\n*ELASTIC\n{material["E"]},{material["nu"]}\n*SOLID SECTION, ELSET=PART, MATERIAL=M\n*BOUNDARY\n')
        for d, nodes in fixed.items():
            f.writelines(f'{k + 1},{d}\n' for k in nodes)
        f.write('*STEP\n*STATIC\n*CLOAD\n')
        for i, d in zip(*np.nonzero(np.abs(forces) > 1e-12)):
            f.write(f'{i + 1},{d + 1},{forces[i, d]:.8g}\n')
        f.write('*NODE FILE\nU\n*EL FILE\nS\n*END STEP\n')
    import os
    r = subprocess.run(['ccx', 'part'], cwd=folder, capture_output=True, text=True, timeout=timeout,
                       env=dict(os.environ, OMP_NUM_THREADS=str(threads), CCX_NPROC_EQUATION_SOLVER=str(threads)))
    frd = folder / 'part.frd'
    if not frd.exists():
        raise RuntimeError('CalculiX gave no result: ' + r.stdout[-300:])
    return read_frd(frd, len(xyz))


def read_frd(path, n):
    move, stress, target = np.full((n, 3), np.nan), np.full((n, 6), np.nan), None
    with open(path) as f:
        for line in f:
            if line.startswith(' -4'):
                target = {'DISP': move, 'STRESS': stress}.get(line.split()[1])
            elif line.startswith(' -3'):
                target = None
            elif target is not None and line.startswith(' -1'):
                i = int(line[3:13]) - 1
                target[i] = [float(line[13 + 12 * k:25 + 12 * k]) for k in range(target.shape[1])]
    if np.isnan(move).any() or np.isnan(stress).any():
        raise RuntimeError('CalculiX did not finish')
    return move, stress


def von_mises(s):
    x, y, z, xy, yz, zx = s.T
    return np.sqrt(((x - y) ** 2 + (y - z) ** 2 + (z - x) ** 2) / 2 + 3 * (xy ** 2 + yz ** 2 + zx ** 2))


def spread(xyz, tris, force, share=1):
    """The force shared over these surface triangles by area (times `share`): a third of each part on its three middle nodes."""
    out = np.zeros_like(xyz)
    a, b, c = (xyz[tris[:, k]] for k in range(3))
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2 * share
    for k in (3, 4, 5):
        np.add.at(out, tris[:, k], np.outer(area / area.sum() / 3, force))
    return out


def outward(xyz, tris, tets):
    """Unit direction pointing out of the part, for each surface triangle."""
    a, b, c = (xyz[tris[:, k]] for k in range(3))
    n = np.cross(b - a, c - a)
    n /= np.linalg.norm(n, axis=1)[:, None] + 1e-30
    # The tetrahedron behind each triangle tells which side is inside.
    owner = {}
    for e in tets:
        for k in range(4):
            owner[tuple(sorted((*e[:k], *e[k + 1:4])))] = e[k]
    behind = xyz[[owner[tuple(sorted(t[:3]))] for t in tris]]
    return np.where((((behind - a) * n).sum(1) > 0)[:, None], -n, n)


def from_axis(xyz, h):
    others = [i for i in range(3) if 'xyz'[i] != h['axis']]
    return np.hypot(xyz[:, others[0]] - h['at'][0], xyz[:, others[1]] - h['at'][1])


def in_box(xyz, box, tol=1e-3):
    return np.all([(xyz[:, i] >= lo - tol) & (xyz[:, i] <= hi + tol) for i, (lo, hi) in enumerate(box)], axis=0)


def held_nodes(xyz, tris, spec):
    skin = np.unique(tris)
    p, held = xyz[skin], spec['held']
    if held['kind'] == 'rest':  # lies on its ends: cannot go down, and one end cannot slide
        ends = [skin[in_box(p, b)] for b in held['boxes']]
        both = np.concatenate(ends)
        return {1: ends[0], 2: both, 3: both}
    take = np.zeros(len(skin), bool)
    for i in held['holes']:
        h = spec['holes'][i]
        d, r = from_axis(p, h), h['d'] / 2
        take |= d <= r + .35
        if held['kind'] == 'screws':  # the screw head also presses a ring of twice the hole's width against the wall
            axis, at = held['face']
            k = 'xyz'.index(axis)
            at = p[:, k].max() if at == 'top' else at
            take |= (d <= 2 * r) & (np.abs(p[:, k] - at) < .05)
    nodes = skin[take]
    return {1: nodes, 2: nodes, 3: nodes}


def loaded_triangles(xyz, tris, out, spec):
    load, force = spec['load'], np.array(spec['force'], float)
    mid = xyz[tris[:, :3]].mean(1)
    pressed = out @ (force / np.linalg.norm(force)) < -.05  # only the side the force pushes on
    if 'hole' in load:
        h = spec['holes'][load['hole']]
        return pressed & np.all([from_axis(xyz[tris[:, k]], h) <= h['d'] / 2 + .35 for k in range(3)], axis=0)
    if 'ring' in load:
        h = spec['holes'][load['ring']]
        return pressed & (from_axis(mid, h) <= h['d'] / 2 + load['width'])
    return pressed & in_box(mid, load['box'])


def sharp_corners(solid, step=0.4):
    """Points along every inner corner sharper than 30 degrees, where the calculated stress has no limit."""
    from collections import defaultdict
    import cadquery as cq
    from OCP.BRepGProp import BRepGProp_Face
    from OCP.BRep import BRep_Tool
    from OCP.gp import gp_Pnt, gp_Vec
    from OCP.GeomAPI import GeomAPI_ProjectPointOnSurf
    faces, points = defaultdict(list), []
    edges = {}
    for f in solid.Faces():
        for e in f.Edges():
            faces[e.hashCode()].append(f)
            edges[e.hashCode()] = e

    def normal(f, p):
        find = GeomAPI_ProjectPointOnSurf(gp_Pnt(*p), BRep_Tool.Surface_s(f.wrapped))
        u, v = find.LowerDistanceParameters()
        q, d = gp_Pnt(), gp_Vec()
        BRepGProp_Face(f.wrapped).Normal(u, v, q, d)
        d = np.array([d.X(), d.Y(), d.Z()])
        return d / (np.linalg.norm(d) + 1e-30)

    for key, fs in faces.items():
        if len(fs) != 2:
            continue
        e = edges[key]
        try:
            at = np.array(e.positionAt(.37).toTuple())
            along = np.array(e.tangentAt(.37).toTuple())
            a, b = (normal(f, at) for f in fs)
        except Exception:
            continue
        if a @ b > np.cos(np.radians(30)):
            continue
        # Step from the edge into face a: if that lies on the outer side of face b, the corner points inwards.
        into = np.cross(a, along)
        for sign in (1, -1):
            if fs[0].distance(cq.Vertex.makeVertex(*(at + sign * .02 * into))) < 1e-3:
                into = sign * into
                break
        if into @ b > 1e-3:
            count = max(2, int(e.Length() / step))
            points += [e.positionAt(t).toTuple() for t in np.linspace(0, 1, count)]
    return np.array(points).reshape(-1, 3)


def nearest(points, targets):
    from scipy.spatial import cKDTree
    return cKDTree(targets).query(points)[0] if len(targets) else np.full(len(points), np.inf)


def element_size(solid):
    """About one element through the typical wall. Each one can bend by itself, so this is enough (see bench/finer.py)."""
    wall = 2 * solid.Volume() / solid.Area()
    return float(np.clip(wall, 1.0, 10.0))


def simulate(folder, solid, spec, material, finer=1.0):
    """Highest stress and movement of the part under its load, and everything needed to draw it."""
    folder = Path(folder)
    solid.exportBrep(str(folder / 'part.brep'))
    size = element_size(solid) / finer
    for _ in range(6):
        xyz, tets, tris = mesh(folder / 'part.brep', size)
        if len(xyz) <= MAX_NODES * finer ** 2:
            break
        size *= 1.3
    out = outward(xyz, tris, tets)
    fixed = held_nodes(xyz, tris, spec)
    pushed = loaded_triangles(xyz, tris, out, spec)
    if min(map(len, fixed.values())) < 3:
        raise ValueError('there is nothing to hold the part by: the place where it is fixed has no material')
    if not pushed.any():
        raise ValueError('the load has nothing to press on: there is no material where it should act')
    force = np.array(spec['force'], float)
    straight = -(out[pushed] @ (force / np.linalg.norm(force)))  # a pin or a rod presses hardest straight ahead, less at the sides
    forces = spread(xyz, tris[pushed], force, straight)
    move, s = solve(folder, xyz, tets, material, fixed, forces)
    stress = von_mises(s)
    far = np.minimum(nearest(xyz, sharp_corners(solid)), nearest(xyz, xyz[np.unique(np.concatenate(list(fixed.values())))])) >= AWAY
    if not far.any():
        far[:] = True
    top = np.argmax(np.where(far, stress, -1))
    return dict(stress=float(stress[top]), at=[round(float(v), 1) for v in xyz[top]], raw_peak=float(stress.max()),
                bend=float(np.linalg.norm(move, axis=1).max()), nodes=len(xyz), elements=len(tets), size=size,
                force_error=float(np.abs(forces.sum(0) - spec['force']).max())), (xyz, tris, out, move, stress, far)

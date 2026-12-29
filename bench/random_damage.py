"""Attacks the grader with damage nobody chose: a random block or rod is cut out of, or added to, every good part.

python -m bench.random_damage <n> <of>   (in the container, writes /out/damage-<n>.json)    ... join   (on the laptop)
Only the measuring checks are used (one piece, size, holes, shape), not weight and strength. Changes of less than 2% of the volume are skipped.
"""
import json, random, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
EACH = 12

if sys.argv[1] == 'join':
    rows = [r for f in sorted((HERE / 'work').glob('damage-*.json')) for r in json.loads(f.read_text())]
    out = dict(parts=len(rows), caught=sum(bool(r['by']) for r in rows), by_the_whole_volume_only=sum(r['by'] == ['shape'] and not r['old'] for r in rows), missed=[r for r in rows if not r['by']])
    (HERE / 'results/random-damage.json').write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))
else:
    import cadquery as cq
    from bench.run import requests
    from maker import geometry
    from maker.families import reference
    n, of, rows = int(sys.argv[1]), int(sys.argv[2]), []
    for i, (name, spec) in enumerate(requests().items()):
        if i % of != n:
            continue
        rnd, space = random.Random(name), {}
        exec(reference(spec, 'cq'), space)
        good = space['result']
        whole, box, k = good.val().Volume(), good.val().BoundingBox(), 0
        lo, hi = [box.xmin, box.ymin, box.zmin], [box.xmax, box.ymax, box.zmax]
        while k < EACH:
            size = [rnd.uniform(.08, .7) * (b - a) for a, b in zip(lo, hi)]
            at = [rnd.uniform(a, b - s) for a, b, s in zip(lo, hi, size)]
            tool = cq.Workplane('XY').box(*size, centered=False).translate(tuple(at))
            kind = rnd.choice(['cut', 'add'])
            bad = good.cut(tool) if kind == 'cut' else good.union(tool)
            change = abs(sum(s.Volume() for s in bad.solids().vals()) - whole) / whole
            if change < .02:
                continue
            k += 1
            solids = bad.solids().vals()
            if len(solids) != 1:
                by, old = ['solid'], True
            else:
                mesh = geometry.Mesh(solids[0])
                by = [c for c, p in (('size', geometry.check_size(geometry.Edges(mesh), spec)), ('holes', geometry.check_holes(mesh, spec)), ('shape', geometry.check_shape(mesh, spec))) if p]
                keep, geometry.check_pieces = geometry.check_pieces, lambda *_: []
                old = bool(set(by) - {'shape'} or geometry.check_shape(mesh, spec))
                geometry.check_pieces = keep
            rows.append(dict(request=name, kind=kind, at=[round(v, 1) for v in at], size=[round(v, 1) for v in size], change=round(change, 3), by=by, old=old))
        Path(f'/out/damage-{n}.json').write_text(json.dumps(rows))
    print(len(rows), 'done')

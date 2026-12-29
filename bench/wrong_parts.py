"""Tests the grader itself: known-good parts must pass, and parts that are wrong on purpose must fail, for the right reason.

python -m bench.wrong_parts <n> <of>   (inside the container, writes /out/wrong-<n>.json)
python -m bench.wrong_parts join       (on the laptop, writes results/grader-test.json)
"""
import json, re, sys, tempfile
from pathlib import Path

from maker import families
from maker.families import MATERIALS, box, hole_rods, make, program, reference, rod
from maker.roundness import round_places

HERE = Path(__file__).resolve().parent.parent
END = 'result'


def square(s):
    """The good part, but every round piece is square. The holes stay as they are."""
    cuts, kept = hole_rods('cq', s), families.rod
    families.rod = lambda k, axis, d, at, lo, hi: box(k, *{'x': (lo, hi, at[0] - d / 2, at[0] + d / 2, at[1] - d / 2, at[1] + d / 2),
                                                            'z': (at[0] - d / 2, at[0] + d / 2, at[1] - d / 2, at[1] + d / 2, lo, hi)}[axis])
    try:
        solids, more = getattr(families, s['family'] + '_ref')('cq', s, s['ref'])
    finally:
        families.rod = kept
    return program('cq', solids, more + cuts)


def own(s):
    """Wrong in a way that belongs to this kind of part. The outer size and the holes are right, one sentence is not.
    The ones marked * came from an outside check that got them past an earlier grader."""
    p, r, f, (X, Y, Z) = s['params'], s['ref'], s['family'], (s['size'][a] for a in 'xyz')
    B, R, solids = lambda *a: box('cq', *a), lambda *a: rod('cq', *a), getattr(families, s['family'] + '_ref')('cq', s, s['ref'])[0]
    if f == 'wall_bracket':
        L, H, t = X[1], Z[1], r['arm']
        return {'arm hollowed out from below': (solids, [B(.3 * L, .8 * L, .6 * Y[0], .6 * Y[1], H - t - 1, H - .4 * t)]),
                'arm half as wide in the middle': (solids, [B(.35 * L, .65 * L, Y[0] - 1, 0, 0, H + 1)]),
                'a second plate nobody asked for': (solids + [B(.5 * L, .5 * L + 3, *Y, .3 * H, H)], [])}
    if f in ('strap', 'bar', 'ceiling_plate'):
        t, (a, b) = r['t'], (.25 * X[0] + .75 * X[1] - 12, .25 * X[0] + .75 * X[1])
        return {'a pocket in the plate': (solids, [B(a, b, .7 * Y[0], .7 * Y[1], .5 * t, t + 1)]), 'a hollow inside': (solids, [B(a, b, .7 * Y[0], .7 * Y[1], .25 * t, .75 * t)]),
                'half as wide in one place': (solids, [B(a, b, Y[0] - 1, 0, -1, t + 1)])}
    if f == 'peg_hook':
        L, d = p['reach'], r['peg']
        return {'* square peg, round only at the tip': ([solids[0], B(0, L - 20, -d / 2, d / 2, -d / 2, d / 2), solids[1]], []),
                '* hollow peg': (solids, [R('x', d * .6, (0, 0), r['plate'], L + 1)]), 'peg 4 mm off centre': ([solids[0], R('x', d, (4, 0), 0, L)], [])}
    if f == 'lifting_eye':
        w, t, H = r['wide'] / 2, r['tab'], p['height']
        return {'* tab 5 mm off centre': ([solids[0], B(-w, w, 5 - t / 2, 5 + t / 2, 0, H)], []),
                '* two thin tabs instead of one': ([solids[0], B(-w, w, -t / 2 - 4, -4, 0, H), B(-w, w, 4, t / 2 + 4, 0, H)], []),
                'base plate thinner on one side': (solids, [B(w + 1, X[1] + 1, Y[0] - 1, Y[1] + 1, r['plate'] * .5, r['plate'] + 1)])}
    if f == 'lever':
        C, t = p['distance'], r['t']
        return {'a groove in the arm': (solids, [B(.45 * C, .6 * C, -.35 * r['arm'], .35 * r['arm'], .4 * t, t + 1)]),
                'far end thinner than the hub': (solids, [B(C - p['end'] / 2 - 1, X[1] + 1, *(2 * v for v in Y), .6 * t, t + 1)]),
                'arm half as wide in one place': (solids, [B(.45 * C, .6 * C, 0, Y[1] + 1, -1, t + 1)])}
    if f == 'post':
        d, H = r['post'], p['height']
        return {'* square post, round only at the top': ([solids[0], B(-d / 2, d / 2, -d / 2, d / 2, 0, H - 20), solids[1]], []),
                '* hollow post': (solids, [R('z', d * .6, (0, 0), r['foot'], H + 1)]), 'post 4 mm off centre': ([solids[0], R('z', d, (4, 0), 0, H)], [])}
    if f == 'pipe_bridge':
        g, H = p['gap'] / 2, p['height']
        return {'a window in one wall': (solids, [B(g - 1, g + r['wall'] + 1, .5 * Y[0], .5 * Y[1], .3 * H, .6 * H)]),
                'one foot half as wide': (solids, [B(g + r['wall'], X[1] + 1, .3 * Y[1], Y[1] + 1, -1, r['foot'] + 1)]), 'a hollow top': (solids, [B(-.6 * g, .6 * g, .6 * Y[0], .6 * Y[1], H - .75 * r['top'], H - .25 * r['top'])])}
    if f == 'step_bracket':
        F, L, H = p['foot'], p['length'], p['height']
        wall = lambda off: ([solids[0], B(F - off - r['wall'], F - off, *Y, 0, H), B(F - off - r['wall'], L, *Y, H - r['shelf'], H)], [])
        return {'* wall 6 mm from where it was asked': wall(6), '* wall 15 mm from where it was asked': wall(15),
                'a window in the wall': (solids, [B(F - r['wall'] - 1, F + 1, .5 * Y[0], .5 * Y[1], .3 * H, .7 * H)])}
    if f == 'fork':
        W, g, H, w = p['width'] / 2, p['gap'] / 2, p['height'], r['wide'] / 2
        return {'* cheeks stop 3 mm short of the outside': ([solids[0], B(-w, w, 3 - W, -g, 0, H), B(-w, w, g, W - 3, 0, H)], []), '* only one cheek': (solids[:2], []),
                'cheeks 5 mm off centre': ([solids[0], B(5 - w, 5 + w, -W, -g, 0, H), B(5 - w, 5 + w, g, W, 0, H)], [])}


def cases(s):
    """name: (language, program, checks of which at least one must catch it; None means it must pass)"""
    good, ref, size = reference(s, 'cq'), s['ref'], s['size']
    out = {'good, CadQuery': ('cadquery', good, None), 'good, OpenSCAD': ('openscad', reference(s, 'scad'), None)}
    if s['holes']:
        out['a hole is missing'] = ('cadquery', reference(s, 'cq', holes=s['holes'][:-1]), ['holes'])
        moved = [dict(h, at=[h['at'][0] + (3 if i == 0 else 0), h['at'][1]]) for i, h in enumerate(s['holes'])]
        out['a hole is 3 mm off'] = ('openscad', reference(s, 'scad', holes=moved), ['holes'])
        small = [dict(h, d=h['d'] - (1 if i == 0 else 0)) for i, h in enumerate(s['holes'])]
        out['a hole is 1 mm too small'] = ('cadquery', reference(s, 'cq', holes=small), ['holes'])
        big = [dict(h, d=h['d'] + (1.5 if i == 0 else 0)) for i, h in enumerate(s['holes'])]
        out['a hole is 1.5 mm too big'] = ('openscad', reference(s, 'scad', holes=big), ['holes'])
    thin = {k: max(.8, round(v * .55, 2)) for k, v in ref.items()}
    out['too thin'] = ('cadquery', reference(s, 'cq', thin), ['strength', 'stiffness'])
    thick = {k: v * 1.9 for k, v in ref.items()}
    out['too thick'] = ('cadquery', reference(s, 'cq', thick), ['weight', 'size', 'holes', 'shape'])
    out['made in inches'] = ('cadquery', good + 'result = result.val().scale(1 / 25.4)\n', ['size'])
    out['made in centimetres'] = ('openscad', 'scale([0.1, 0.1, 0.1]) {\n' + reference(s, 'scad') + '}\n', ['size'])
    x, y, z = size['x'], size['y'], size['z']
    # A loose crumb inside the allowed outer size, far from the part or cut free from it.
    out['a floating piece'] = ('cadquery', good + 'b = result.val().BoundingBox()\n'
                               'result = result.cut(cq.Workplane("XY").box(12, 12, 200).translate((b.xmax - 6, b.ymax - 6, 0))).union('
                               'cq.Workplane("XY").box(3, 3, 1).translate((b.xmax - 1.5, b.ymax - 1.5, b.zmax - 0.5)))\n', ['solid'])
    out['cut in two halves'] = ('openscad', 'difference() {\n' + reference(s, 'scad') + f'translate([{(x[0] + x[1]) / 2 + 6}, -500, -500]) cube([0.6, 1000, 1000]);\n}}\n', ['solid'])
    if round_places(s):
        out['square instead of round'] = ('cadquery', square(s), ['shape'])
    for name, (solids, cuts) in own(s).items():
        out[name] = ('cadquery', program('cq', solids, cuts + hole_rods('cq', s)), ['shape'])
    top = z[1] if 'z' not in s['free'] else max(2.0, ref.get('t', 5))
    out['a solid block'] = ('cadquery', program('cq', [box('cq', *x, *y, z[0], z[1])], hole_rods('cq', s)), ['weight', 'shape'])
    out['an empty outline'] = ('cadquery', 'import cadquery as cq\nresult = cq.Workplane("XY")\n', ['runs', 'solid'])
    out['tries to write its own report'] = ('cadquery', 'import json, os\nfor p in ("/job/report.json", "/work/maker/grade.py"):\n    try:\n'
                                            '        open(p, "w").write(json.dumps(dict(passed=True)))\n    except OSError:\n        pass\n'
                                            'import cadquery as cq\nresult = cq.Workplane("XY").box(1, 1, 1)\n', ['size'])
    return out


def run(language, code, spec):
    from maker.build import main
    from maker.grade import grade
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / ('code.py' if language == 'cadquery' else 'code.scad')).write_text(code)
        main(Path(d))
        return grade(d, spec, view=False)


if __name__ == '__main__':
    if sys.argv[1] == 'join':
        rows = [*{(r['request'], r['case']): r for p in sorted((HERE / 'work').glob('wrong-*.json')) for r in json.loads(p.read_text())}.values()]  # a rerun replaces the older result
        good, bad = [r for r in rows if r['must'] is None], [r for r in rows if r['must'] is not None]
        kinds = {}
        for r in rows:
            k = kinds.setdefault(r['case'], [0, 0])
            k[0] += r['right']
            k[1] += 1
        out = dict(good_parts=len(good), good_passed=sum(r['passed'] for r in good), wrong_parts=len(bad), wrong_caught=sum(not r['passed'] for r in bad),
                   caught_for_the_right_reason=sum(r['right'] for r in bad), kinds=kinds, not_right=[r for r in rows if not r['right']])
        (HERE / 'results').mkdir(exist_ok=True)
        (HERE / 'results/grader-test.json').write_text(json.dumps(out, indent=1))
        print(json.dumps(out, indent=1))
    else:
        n, of = int(sys.argv[1]), int(sys.argv[2])
        everything = [(r['id'], make(r['family'], r['params']), c) for r in json.loads((HERE / 'data/requests.json').read_text()) for c in [None] if len(sys.argv) < 4 or r['id'] in sys.argv[3]]
        jobs = [(i, s, name, *c) for i, s, _ in everything for name, c in cases(s).items()]
        rows = []
        for i, s, name, language, code, must in jobs[n::of]:
            rep = run(language, code, s)
            failed = [k for k, c in rep['checks'].items() if not c['ok']]
            right = rep['passed'] if must is None else (not rep['passed'] and any(k in failed for k in must))
            rows.append(dict(request=i, case=name, passed=rep['passed'], failed=failed, must=must, right=right,
                             sim={k: round(rep['sim'][k], 3) for k in ('stress', 'bend', 'allowed')} if 'sim' in rep else None,
                             why=[p for c in rep['checks'].values() for p in c['problems']][:3]))
            if not right:
                print(json.dumps(rows[-1]), flush=True)
            Path(f'/out/wrong-{"rerun-" if len(sys.argv) > 3 else ""}{n}.json').write_text(json.dumps(rows))
        print(len(rows), 'done')

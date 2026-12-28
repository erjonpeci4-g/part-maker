"""The 30 part requests: written by hand here, then finished by the simulation.

python -m bench.set_requests <n> <of>     (inside the container; n-th of `of` equal shares, writes work/fit-<n>.json)
python -m bench.set_requests join         (on the laptop: joins the shares into data/requests.json)

For each one, the sizes of a known-good answer are scaled until it is about 15% stronger than needed. The weight
limit is then 1.4 times what that answer weighs. So the limit is reachable, and simply making everything thick fails.
"""
import json, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
R = lambda fam, start, **p: (fam, p, start)

REQUESTS = {
    # practice: used while tuning the prompts
    'bracket-20kg': R('wall_bracket', dict(plate=5, arm=5), width=60, height=80, reach=120, hole=6, hole_side=18, hole_z=50, kg=20, material='steel', bend=2),
    'bracket-6kg': R('wall_bracket', dict(plate=5, arm=5), width=50, height=60, reach=90, hole=5, hole_side=15, hole_z=36, kg=6, material='aluminium', bend=1.5),
    'bracket-printed': R('wall_bracket', dict(plate=8, arm=8), width=40, height=60, reach=70, hole=5, hole_side=12, hole_z=36, kg=3, material='pla', bend=2),
    'strap-900kg': R('strap', dict(t=4), distance=140, width=40, hole=12, kg=900, material='steel', max_thick=20),
    'strap-500kg': R('strap', dict(t=4), distance=90, width=30, hole=10, kg=500, material='aluminium', max_thick=20),
    'bar-100kg': R('bar', dict(t=8), length=300, width=50, kg=100, material='steel', max_thick=40, bend=2),
    'bar-40kg': R('bar', dict(t=8), length=200, width=40, kg=40, material='aluminium', max_thick=40, bend=1.5),
    'ceiling-60kg': R('ceiling_plate', dict(t=4), length=100, width=100, hole=6, hole_x=40, hole_y=40, eye=10, kg=60, material='steel', max_thick=20, bend=1),
    'ceiling-25kg': R('ceiling_plate', dict(t=4), length=120, width=70, hole=5, hole_x=50, hole_y=25, eye=8, kg=25, material='aluminium', max_thick=20, bend=1),
    'ceiling-printed': R('ceiling_plate', dict(t=6), length=80, width=60, hole=5, hole_x=32, hole_y=22, eye=10, kg=8, material='pla', max_thick=25, bend=1),
    # sealed: seven kinds of part that never appear above
    'hook-15kg': R('peg_hook', dict(plate=4, peg=10), width=40, height=80, reach=70, hole=5, hole_z=30, kg=15, material='steel', bend=1),
    'hook-5kg': R('peg_hook', dict(plate=4, peg=10), width=30, height=60, reach=50, hole=4, hole_z=22, kg=5, material='aluminium', bend=1),
    'hook-printed': R('peg_hook', dict(plate=8, peg=14), width=50, height=90, reach=60, hole=5, hole_z=36, kg=4, material='pla', bend=2),
    'lift-300kg': R('lifting_eye', dict(plate=8, wide=36, tab=8), length=110, width=70, height=70, hole=9, hole_x=43, hole_y=24, eye=16, eye_z=50, kg=300, material='steel', safety=3),
    'lift-100kg': R('lifting_eye', dict(plate=8, wide=30, tab=8), length=90, width=60, height=60, hole=7, hole_x=35, hole_y=20, eye=14, eye_z=43, kg=100, material='aluminium', safety=3),
    'lift-800kg': R('lifting_eye', dict(plate=12, wide=46, tab=12), length=140, width=90, height=90, hole=11, hole_x=56, hole_y=32, eye=22, eye_z=64, kg=800, material='steel', safety=3),
    'lever-30kg': R('lever', dict(t=8, arm=20), distance=120, hub=36, bore=16, end=22, hole=8, kg=30, material='steel', max_thick=25, bend=1),
    'lever-12kg': R('lever', dict(t=8, arm=16), distance=90, hub=30, bore=12, end=18, hole=6, kg=12, material='aluminium', max_thick=25, bend=1),
    'lever-60kg': R('lever', dict(t=10, arm=26), distance=160, hub=44, bore=20, end=28, hole=10, kg=60, material='stainless', max_thick=30, bend=1.5),
    'post-20kg': R('post', dict(foot=6, post=16), foot=90, height=120, hole=7, hole_at=25, kg=20, material='steel', bend=1.5),
    'post-8kg': R('post', dict(foot=6, post=14), foot=70, height=100, hole=5, hole_at=19, kg=8, material='aluminium', bend=1.5),
    'post-45kg': R('post', dict(foot=8, post=22), foot=120, height=150, hole=9, hole_at=34, kg=45, material='stainless', bend=2),
    'pipe-150kg': R('pipe_bridge', dict(foot=5, wall=5, top=5), length=120, width=40, height=45, gap=50, gap_height=36, hole=7, hole_x=48, kg=150, material='steel', bend=1),
    'pipe-40kg': R('pipe_bridge', dict(foot=4, wall=4, top=4), length=90, width=30, height=34, gap=34, gap_height=26, hole=5, hole_x=37, kg=40, material='aluminium', bend=1),
    'pipe-printed': R('pipe_bridge', dict(foot=5, wall=5, top=5), length=84, width=30, height=34, gap=28, gap_height=22, hole=5, hole_x=34, kg=15, material='pla', bend=1),
    'step-25kg': R('step_bracket', dict(foot=5.5, wall=5, shelf=5), foot=50, length=110, width=60, height=50, hole=6, hole_x=20, hole_y=18, kg=25, material='steel', bend=2),
    'step-8kg': R('step_bracket', dict(foot=5, wall=5, shelf=5), foot=40, length=90, width=50, height=40, hole=5, hole_x=16, hole_y=15, kg=8, material='aluminium', bend=2),
    'step-60kg': R('step_bracket', dict(foot=8, wall=8, shelf=8), foot=60, length=120, width=80, height=70, hole=8, hole_x=24, hole_y=26, kg=60, material='stainless', bend=2),
    'fork-200kg': R('fork', dict(base=7, wide=26), length=110, width=40, height=60, gap=20, hole=9, hole_x=42, pin=10, pin_z=45, kg=200, material='steel', max_base=16, safety=2.5),
    'fork-60kg': R('fork', dict(base=7, wide=22), length=90, width=34, height=50, gap=16, hole=7, hole_x=34, pin=8, pin_z=38, kg=60, material='aluminium', max_base=14, safety=2.5),
}


def fit(name):
    from maker.families import make, reference
    from maker.grade import grade
    from maker.materials import MATERIALS
    fam, params, start = REQUESTS[name]
    params = dict(params, weight=1e6, ref=start)
    spec = make(fam, params)
    sizes, best = dict(start), None
    allowed = MATERIALS[spec['material']]['yield_'] / spec['safety']
    for _ in range(7):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'code.py').write_text(reference(spec, 'cq', sizes))
            from maker.build import main
            main(Path(d))
            r = grade(d, spec, view=False)
        if 'sim' not in r:
            return dict(error=r, sizes=sizes)
        used = r['sim']['stress'] / allowed
        used_bend = r['sim']['bend'] / spec['bend'] if spec['bend'] else 0
        good = used <= 1 / 1.1 and used_bend <= 1 / 1.1 and all(c['ok'] for c in r['checks'].values())
        if good and (best is None or r['weight'] < best[1]):
            best = (sizes, r['weight'], used, used_bend)
        if good and max(used, used_bend) > .7:
            break
        grow = max((used * 1.15) ** .5, (used_bend * 1.15) ** (1 / 3))
        new = {k: max(1.5, round(v * grow * 2) / 2) for k, v in sizes.items()}
        if new == sizes:
            if good:
                break
            new = {k: v + .5 for k, v in sizes.items()}
        sizes = new
    if not best:
        return dict(error=r, sizes=sizes)
    limit = best[1] * 1.4
    limit = round(limit, -1) if limit > 200 else round(limit)
    return dict(params=dict(params, ref=best[0], weight=limit), weighs=best[1], used=round(best[2], 3), used_bend=round(best[3], 3))


if __name__ == '__main__':
    if sys.argv[1] == 'join':
        found = {}
        for p in (HERE / 'work').glob('fit-*.json'):
            found.update(json.loads(p.read_text()))
        bad = [k for k in REQUESTS if 'params' not in found.get(k, {})]
        for k in REQUESTS:
            print(k, found.get(k) if k in bad else {x: y for x, y in found[k].items() if x != 'params'} | found[k]['params']['ref'] | dict(limit=found[k]['params']['weight']))
        if bad:
            sys.exit(f'not finished: {bad}')
        out = [dict(id=k, family=REQUESTS[k][0], params=found[k]['params']) for k in REQUESTS]
        (HERE / 'data/requests.json').write_text(json.dumps(out, indent=1))
    else:
        n, of = int(sys.argv[1]), int(sys.argv[2])
        out = {}
        done = {k for p in Path('/out').glob('fit-*.json') for k, v in json.loads(p.read_text()).items() if 'params' in v}
        for name in [k for k in REQUESTS if k not in done][n::of]:
            out[name] = fit(name)
            Path(f'/out/fit-{len(done)}-{n}.json').write_text(json.dumps(out))
            print(name, str(out[name])[:400], flush=True)

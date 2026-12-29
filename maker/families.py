"""The kinds of part this project knows. Each one turns a few numbers into a full, measurable request.

A request says what is fixed (outer sizes, holes, where it is held, where the load goes, weight limit) and leaves
the rest to the designer (thicknesses and widths). Millimetres, Z is up. `ref` holds the free sizes of a known-good answer,
written both ways: `cadquery(spec)` and `openscad(spec)`.
"""
from maker.materials import G, MATERIALS

FAMILIES = {}


def family(split, title):
    def add(f):
        FAMILIES[f.__name__] = dict(make=f, split=split, title=title)
        return f
    return add


def n(x):
    return f'{x:g}'


def hole(d, axis, at, what):
    """A round hole straight through along `axis`; `at` is its centre in the other two axes, in x, y, z order."""
    return dict(d=d, axis=axis, at=list(at), what=what)


def pad(axis, side, at, box, what):
    """A flat place that must exist: the outermost surface on `side` of `axis`, at coordinate `at`, over `box`."""
    return dict(axis=axis, side=side, at=at, box=box, what=what)


def box(cq_or_scad, x0, x1, y0, y1, z0, z1):
    s, a = (x1 - x0, y1 - y0, z1 - z0), (x0, y0, z0)
    if cq_or_scad == 'cq':
        return f'cq.Workplane("XY").box({n(s[0])}, {n(s[1])}, {n(s[2])}, centered=False).translate(({n(a[0])}, {n(a[1])}, {n(a[2])}))'
    return f'translate([{n(a[0])}, {n(a[1])}, {n(a[2])}]) cube([{n(s[0])}, {n(s[1])}, {n(s[2])}]);'


def rod(kind, axis, d, at, lo, hi):
    """A round bar along `axis` from lo to hi. `at` is its centre in the other two axes."""
    if kind == 'cq':
        c = {'x': (lo, *at), 'y': (at[0], lo, at[1]), 'z': (*at, lo)}[axis]
        v = {'x': '1, 0, 0', 'y': '0, 1, 0', 'z': '0, 0, 1'}[axis]
        return (f'cq.Workplane("XY").add(cq.Solid.makeCylinder({n(d / 2)}, {n(hi - lo)}, '
                f'cq.Vector({n(c[0])}, {n(c[1])}, {n(c[2])}), cq.Vector({v})))')
    c = {'x': (lo, *at), 'y': (at[0], hi, at[1]), 'z': (*at, lo)}[axis]
    turn = {'x': 'rotate([0, 90, 0]) ', 'y': 'rotate([90, 0, 0]) ', 'z': ''}[axis]
    return f'translate([{n(c[0])}, {n(c[1])}, {n(c[2])}]) {turn}cylinder(h={n(hi - lo)}, d={n(d)});'


def program(kind, solids, cuts):
    if kind == 'cq':
        lines = ['import cadquery as cq', f'result = {solids[0]}']
        lines += [f'result = result.union({s})' for s in solids[1:]] + [f'result = result.cut({c})' for c in cuts]
        return '\n'.join(lines) + '\n'
    inner = '\n    '.join(solids)
    return 'difference() {\n  union() {\n    ' + inner + '\n  }\n  ' + '\n  '.join(cuts) + '\n}\n'


def hole_rods(kind, spec):
    lo = {a: spec['size'][a][0] - 5 for a in 'xyz'}
    hi = {a: (spec['size'][a][1]) + 5 for a in 'xyz'}
    return [rod(kind, h['axis'], h['d'], h['at'], lo[h['axis']], hi[h['axis']]) for h in spec['holes']]


def base(fam, p, says, material, kg, direction, **more):
    force = [round(kg * G * v, 2) for v in direction]
    return dict(family=fam, params=p, says=says, material=material, kg=kg, force=force, safety=p.get('safety', 2.0),
                bend=p.get('bend'), weight=p['weight'], ref=p.get('ref'), clear=[], pads=[], **more)


# ---------------------------------------------------------------- practice kinds (used while tuning)
@family('practice', 'Wall bracket')
def wall_bracket(p):
    W, H, L, d, yo, zh, kg, m = (p[k] for k in ('width', 'height', 'reach', 'hole', 'hole_side', 'hole_z', 'kg', 'material'))
    s = base('wall_bracket', p, f'A {MATERIALS[m]["name"]} L-shaped wall bracket for a shelf that must hold {n(kg)} kg at its front end.',
             m, kg, (0, 0, -1),
             size={'x': [0, L], 'y': [-W / 2, W / 2], 'z': [0, H]}, free={},
             holes=[hole(d, 'x', (y, zh), 'screw hole') for y in (-yo, yo)],
             held=dict(kind='screws', holes=[0, 1], face=('x', 0)),
             load=dict(box=[[L - 20, L], [-W / 2, W / 2], [H - 1, H + 1]]),
             parts=[f'A flat back plate against the wall: its back face lies on x = 0 and covers y from {n(-W / 2)} to {n(W / 2)} and z from 0 to {n(H)}. You choose its thickness.',
                    f'A flat arm that sticks out from the wall: its top face lies on z = {n(H)} and covers x from 0 to {n(L)} and y from {n(-W / 2)} to {n(W / 2)}. You choose its thickness.'])
    s['pads'] = [pad('x', -1, 0, [[None] * 2, [-W / 2, W / 2], [0, H]], 'back face against the wall'),
                 pad('z', 1, H, [[0, L], [-W / 2, W / 2], [None] * 2], 'top face of the arm')]
    s['load_text'] = f'{n(kg)} kg pressing down on the top of the arm, on its last 20 mm (x from {n(L - 20)} to {n(L)}).'
    return s


def wall_bracket_ref(k, s, r):
    x, y, z = s['size']['x'], s['size']['y'], s['size']['z']
    return [box(k, 0, r['plate'], *y, *z), box(k, 0, x[1], *y, z[1] - r['arm'], z[1])], []


@family('practice', 'Flat strap')
def strap(p):
    C, W, d, kg, m, T = (p[k] for k in ('distance', 'width', 'hole', 'kg', 'material', 'max_thick'))
    s = base('strap', p, f'A flat {MATERIALS[m]["name"]} strap with a bolt hole at each end that must carry a pull of {n(kg)} kg.',
             m, kg, (1, 0, 0),
             size={'x': [-W / 2, C + W / 2], 'y': [-W / 2, W / 2], 'z': [0, T]}, free={'z': 'thickness'},
             holes=[hole(d, 'z', (0, 0), 'bolt hole'), hole(d, 'z', (C, 0), 'bolt hole')],
             held=dict(kind='bore', holes=[0]), load=dict(hole=1),
             parts=[f'A flat strap lying on z = 0. It covers x from {n(-W / 2)} to {n(C + W / 2)} and y from {n(-W / 2)} to {n(W / 2)}. You choose its thickness, at most {n(T)} mm.'])
    s['load_text'] = f'{n(kg)} kg pulling along +x in the hole at x = {n(C)}, while the hole at x = 0 is held.'
    return s


def strap_ref(k, s, r):
    return [box(k, *s['size']['x'], *s['size']['y'], 0, r['t'])], []


@family('practice', 'Small bridge bar')
def bar(p):
    L, W, kg, m, T = (p[k] for k in ('length', 'width', 'kg', 'material', 'max_thick'))
    s = base('bar', p, f'A flat {MATERIALS[m]["name"]} bar that rests on its two ends like a small bridge and must hold {n(kg)} kg in the middle.',
             m, kg, (0, 0, -1),
             size={'x': [-L / 2, L / 2], 'y': [-W / 2, W / 2], 'z': [0, T]}, free={'z': 'thickness'}, holes=[],
             held=dict(kind='rest', boxes=[[[-L / 2 - 1, -L / 2 + .05], [-W, W], [-1, .1]], [[L / 2 - .05, L / 2 + 1], [-W, W], [-1, .1]]]),
             load=dict(box=[[-20, 20], [-W / 2, W / 2], [.5, T + 1]]),
             parts=[f'A solid bar lying on z = 0. It covers x from {n(-L / 2)} to {n(L / 2)} and y from {n(-W / 2)} to {n(W / 2)}. You choose its thickness, at most {n(T)} mm.'])
    s['load_text'] = f'{n(kg)} kg pressing down on the top, on the middle 40 mm (x from -20 to 20). It rests on its two ends.'
    s['pads'] = [pad('z', -1, 0, [[-L / 2, L / 2], [-W / 2, W / 2], [None] * 2], 'flat underside')]
    return s


def bar_ref(k, s, r):
    return [box(k, *s['size']['x'], *s['size']['y'], 0, r['t'])], []


@family('practice', 'Ceiling plate')
def ceiling_plate(p):
    L, W, d, xo, yo, D, kg, m, T = (p[k] for k in ('length', 'width', 'hole', 'hole_x', 'hole_y', 'eye', 'kg', 'material', 'max_thick'))
    s = base('ceiling_plate', p, f'A {MATERIALS[m]["name"]} plate screwed to the ceiling at its four corners, with a hole in the middle where {n(kg)} kg hangs.',
             m, kg, (0, 0, -1),
             size={'x': [-L / 2, L / 2], 'y': [-W / 2, W / 2], 'z': [0, T]}, free={'z': 'thickness'},
             holes=[hole(d, 'z', (x, y), 'screw hole') for x in (-xo, xo) for y in (-yo, yo)] + [hole(D, 'z', (0, 0), 'middle hole')],
             held=dict(kind='screws', holes=[0, 1, 2, 3], face=('z', 'top')), load=dict(ring=4, width=5),
             parts=[f'A flat plate lying on z = 0. It covers x from {n(-L / 2)} to {n(L / 2)} and y from {n(-W / 2)} to {n(W / 2)}. You choose its thickness, at most {n(T)} mm.'])
    s['load_text'] = f'{n(kg)} kg pulling down on the top face, on a 5 mm wide ring around the middle hole. The plate is held at its four screws.'
    s['pads'] = [pad('z', -1, 0, [[-L / 2, L / 2], [-W / 2, W / 2], [None] * 2], 'flat underside')]
    return s


def ceiling_plate_ref(k, s, r):
    return [box(k, *s['size']['x'], *s['size']['y'], 0, r['t'])], []


# ---------------------------------------------------------------- sealed kinds (scored once, at the end)
@family('sealed', 'Coat hook')
def peg_hook(p):
    W, H, L, d, zo, kg, m = (p[k] for k in ('width', 'height', 'reach', 'hole', 'hole_z', 'kg', 'material'))
    s = base('peg_hook', p, f'A {MATERIALS[m]["name"]} coat hook: a wall plate with a round peg that must hold {n(kg)} kg at its tip.',
             m, kg, (0, 0, -1),
             size={'x': [0, L], 'y': [-W / 2, W / 2], 'z': [-H / 2, H / 2]}, free={},
             holes=[hole(d, 'x', (0, z), 'screw hole') for z in (-zo, zo)],
             held=dict(kind='screws', holes=[0, 1], face=('x', 0)),
             load=dict(box=[[L - 15, L], [-W, W], [-H, H]], pressed=True),
             parts=[f'A flat wall plate: its back face lies on x = 0 and covers y from {n(-W / 2)} to {n(W / 2)} and z from {n(-H / 2)} to {n(H / 2)}. You choose its thickness.',
                    f'A round solid peg along the x axis (centre at y = 0, z = 0) that sticks out of the plate to x = {n(L)}. You choose its diameter.'])
    s['pads'] = [pad('x', -1, 0, [[None] * 2, [-W / 2, W / 2], [-H / 2, H / 2]], 'back face against the wall')]
    s['load_text'] = f'{n(kg)} kg pressing down on the top of the peg, on its last 15 mm (x from {n(L - 15)} to {n(L)}).'
    return s


def peg_hook_ref(k, s, r):
    return [box(k, 0, r['plate'], *s['size']['y'], *s['size']['z']), rod(k, 'x', r['peg'], (0, 0), 0, s['size']['x'][1])], []


@family('sealed', 'Lifting eye')
def lifting_eye(p):
    L, W, H, d, xo, yo, D, ze, kg, m = (p[k] for k in ('length', 'width', 'height', 'hole', 'hole_x', 'hole_y', 'eye', 'eye_z', 'kg', 'material'))
    s = base('lifting_eye', p, f'A {MATERIALS[m]["name"]} lifting eye: a base plate with four bolts and an upright tab with a hole, for lifting {n(kg)} kg.',
             m, kg, (0, 0, 1),
             size={'x': [-L / 2, L / 2], 'y': [-W / 2, W / 2], 'z': [0, H]}, free={},
             holes=[hole(d, 'z', (x, y), 'bolt hole') for x in (-xo, xo) for y in (-yo, yo)] + [hole(D, 'y', (0, ze), 'lifting hole')],
             held=dict(kind='screws', holes=[0, 1, 2, 3], face=('z', 0)), load=dict(hole=4),
             parts=[f'A flat base plate lying on z = 0. It covers x from {n(-L / 2)} to {n(L / 2)} and y from {n(-W / 2)} to {n(W / 2)}. You choose its thickness.',
                    f'An upright tab standing on the middle of the base plate, centred on x = 0 and y = 0, reaching up to z = {n(H)}. You choose its width along x and its thickness along y. It must not cover the bolt holes.'])
    s['pads'] = [pad('z', -1, 0, [[-L / 2, L / 2], [-W / 2, W / 2], [None] * 2], 'flat underside')]
    s['load_text'] = f'{n(kg)} kg pulling straight up in the lifting hole. The base plate is held at its four bolts.'
    return s


def lifting_eye_ref(k, s, r):
    return [box(k, *s['size']['x'], *s['size']['y'], 0, r['plate']),
            box(k, -r['wide'] / 2, r['wide'] / 2, -r['tab'] / 2, r['tab'] / 2, 0, s['size']['z'][1])], []


@family('sealed', 'Lever')
def lever(p):
    C, D1, d1, D2, d2, kg, m, T = (p[k] for k in ('distance', 'hub', 'bore', 'end', 'hole', 'kg', 'material', 'max_thick'))
    s = base('lever', p, f'A flat {MATERIALS[m]["name"]} lever with a round hub on a shaft and a hole at the far end that is pulled sideways with {n(kg)} kg.',
             m, kg, (0, -1, 0),
             size={'x': [-D1 / 2, C + D2 / 2], 'y': [-D1 / 2, D1 / 2], 'z': [0, T]}, free={'z': 'thickness'},
             holes=[hole(d1, 'z', (0, 0), 'shaft hole'), hole(d2, 'z', (C, 0), 'end hole')],
             held=dict(kind='bore', holes=[0]), load=dict(hole=1),
             parts=[f'A round hub with outer diameter {n(D1)}, centred on x = 0, y = 0, standing on z = 0.',
                    f'A round end with outer diameter {n(D2)}, centred on x = {n(C)}, y = 0, standing on z = 0.',
                    f'A straight arm that joins the hub and the round end, also on z = 0. You choose the arm width (no wider than the hub) and the thickness of everything along z, at most {n(T)} mm.'])
    s['load_text'] = f'{n(kg)} kg pulling along -y in the hole at x = {n(C)}. The shaft hole at x = 0 is held.'
    return s


def lever_ref(k, s, r):
    p, t = s['params'], r['t']
    return [rod(k, 'z', p['hub'], (0, 0), 0, t), rod(k, 'z', p['end'], (p['distance'], 0), 0, t),
            box(k, 0, p['distance'], -r['arm'] / 2, r['arm'] / 2, 0, t)], []


@family('sealed', 'Post on a round foot')
def post(p):
    D, H, d, o, kg, m = (p[k] for k in ('foot', 'height', 'hole', 'hole_at', 'kg', 'material'))
    s = base('post', p, f'A {MATERIALS[m]["name"]} round post on a round foot with four screws that must take a sideways push of {n(kg)} kg at the top.',
             m, kg, (1, 0, 0),
             size={'x': [-D / 2, D / 2], 'y': [-D / 2, D / 2], 'z': [0, H]}, free={},
             holes=[hole(d, 'z', (x, y), 'screw hole') for x in (-o, o) for y in (-o, o)],
             held=dict(kind='screws', holes=[0, 1, 2, 3], face=('z', 0)),
             load=dict(box=[[-D, D], [-D, D], [H - 15, H]], pressed=True),
             parts=[f'A flat round foot with diameter {n(D)}, centred on x = 0, y = 0, lying on z = 0. You choose its thickness.',
                    f'A round solid post in the middle of the foot, centred on x = 0, y = 0, reaching up to z = {n(H)}. You choose its diameter. It must not cover the screw holes.'])
    s['load_text'] = f'{n(kg)} kg pushing along +x on the side of the post, on its top 15 mm. The foot is held at its four screws.'
    return s


def post_ref(k, s, r):
    p = s['params']
    return [rod(k, 'z', p['foot'], (0, 0), 0, r['foot']), rod(k, 'z', r['post'], (0, 0), 0, p['height'])], []


@family('sealed', 'Pipe bridge')
def pipe_bridge(p):
    L, W, H, gap, hi, d, xo, kg, m = (p[k] for k in ('length', 'width', 'height', 'gap', 'gap_height', 'hole', 'hole_x', 'kg', 'material'))
    s = base('pipe_bridge', p, f'A {MATERIALS[m]["name"]} bridge over a pipe, with a screw foot on each side, that must hold {n(kg)} kg on top.',
             m, kg, (0, 0, -1),
             size={'x': [-L / 2, L / 2], 'y': [-W / 2, W / 2], 'z': [0, H]}, free={},
             holes=[hole(d, 'z', (x, 0), 'screw hole') for x in (-xo, xo)],
             held=dict(kind='screws', holes=[0, 1], face=('z', 0)),
             load=dict(box=[[-gap / 2, gap / 2], [-W / 2, W / 2], [H - .5, H + 1]]),
             parts=[f'Two flat feet lying on z = 0, one on each side. The left foot reaches out to x = {n(-L / 2)} and the right foot to x = {n(L / 2)}. You choose their thickness.',
                    f'Two upright walls, one on each side of the tunnel, that join the feet to the top.',
                    f'A flat top whose upper face lies on z = {n(H)}, at least from x = {n(-gap / 2)} to {n(gap / 2)}. You choose the thickness of the walls and the top.',
                    f'Everything covers y from {n(-W / 2)} to {n(W / 2)}.'])
    s['clear'] = [dict(box=[[-gap / 2, gap / 2], [-W / 2, W / 2], [0, hi]], what='tunnel for the pipe')]
    s['pads'] = [pad('z', 1, H, [[-gap / 2, gap / 2], [-W / 2, W / 2], [None] * 2], 'flat top')]
    s['load_text'] = f'{n(kg)} kg pressing down on the top (x from {n(-gap / 2)} to {n(gap / 2)}). The feet are held at their screws.'
    return s


def pipe_bridge_ref(k, s, r):
    p, y = s['params'], s['size']['y']
    g, L, H = p['gap'] / 2, p['length'] / 2, p['height']
    return [box(k, -L, -g, *y, 0, r['foot']), box(k, g, L, *y, 0, r['foot']), box(k, -g - r['wall'], -g, *y, 0, H),
            box(k, g, g + r['wall'], *y, 0, H), box(k, -g - r['wall'], g + r['wall'], *y, H - r['top'], H)], []


@family('sealed', 'Step bracket')
def step_bracket(p):
    F, L, W, H, d, xh, yo, kg, m = (p[k] for k in ('foot', 'length', 'width', 'height', 'hole', 'hole_x', 'hole_y', 'kg', 'material'))
    s = base('step_bracket', p, f'A Z-shaped {MATERIALS[m]["name"]} step bracket: a foot screwed to the floor, an upright wall and a raised shelf that must hold {n(kg)} kg at its end.',
             m, kg, (0, 0, -1),
             size={'x': [0, L], 'y': [-W / 2, W / 2], 'z': [0, H]}, free={},
             holes=[hole(d, 'z', (xh, y), 'screw hole') for y in (-yo, yo)],
             held=dict(kind='screws', holes=[0, 1], face=('z', 0)),
             load=dict(box=[[L - 15, L], [-W / 2, W / 2], [H - 1, H + 1]]),
             parts=[f'A flat foot lying on z = 0, covering x from 0 to {n(F)}. You choose its thickness.',
                    f'An upright wall at the end of the foot, going up from z = 0 to z = {n(H)}. Its outer face lies on x = {n(F)}. You choose its thickness.',
                    f'A flat raised shelf whose top face lies on z = {n(H)}, from the wall to x = {n(L)}. You choose its thickness. It must not cover the screw holes.',
                    f'Everything covers y from {n(-W / 2)} to {n(W / 2)}.'])
    s['clear'] = [dict(box=[[F + 1, L], [-W / 2, W / 2], [0, H * .6]], what='space under the raised shelf')]
    s['pads'] = [pad('z', -1, 0, [[0, F], [-W / 2, W / 2], [None] * 2], 'underside of the foot'),
                 pad('z', 1, H, [[F, L], [-W / 2, W / 2], [None] * 2], 'top of the raised shelf')]
    s['load_text'] = f'{n(kg)} kg pressing down on the raised shelf, on its last 15 mm (x from {n(L - 15)} to {n(L)}). The foot is held at its screws.'
    return s


def step_bracket_ref(k, s, r):
    p, y = s['params'], s['size']['y']
    F, L, H = p['foot'], p['length'], p['height']
    return [box(k, 0, F, *y, 0, r['foot']), box(k, F - r['wall'], F, *y, 0, H), box(k, F - r['wall'], L, *y, H - r['shelf'], H)], []


@family('sealed', 'Fork')
def fork(p):
    L, W, H, gap, d, xo, D, ze, kg, m = (p[k] for k in ('length', 'width', 'height', 'gap', 'hole', 'hole_x', 'pin', 'pin_z', 'kg', 'material'))
    s = base('fork', p, f'A {MATERIALS[m]["name"]} fork: a base plate with two screws and two upright cheeks with a pin through them, for a pull of {n(kg)} kg.',
             m, kg, (0, 0, 1),
             size={'x': [-L / 2, L / 2], 'y': [-W / 2, W / 2], 'z': [0, H]}, free={},
             holes=[hole(d, 'z', (x, 0), 'screw hole') for x in (-xo, xo)] + [hole(D, 'y', (0, ze), 'pin hole')],
             held=dict(kind='screws', holes=[0, 1], face=('z', 0)), load=dict(hole=2),
             parts=[f'A flat base plate lying on z = 0. It covers x from {n(-L / 2)} to {n(L / 2)} and y from {n(-W / 2)} to {n(W / 2)}. You choose its thickness, at most {n(p["max_base"])} mm.',
                    f'Two upright cheeks standing on the base plate, one from y = {n(-W / 2)} to y = {n(-gap / 2)} and one from y = {n(gap / 2)} to y = {n(W / 2)}, both centred on x = 0 and reaching up to z = {n(H)}. You choose their width along x. They must not cover the screw holes.'])
    s['clear'] = [dict(box=[[-L / 2, L / 2], [-gap / 2, gap / 2], [p['max_base'], H]], what='slot between the cheeks')]
    s['pads'] = [pad('z', -1, 0, [[-L / 2, L / 2], [-W / 2, W / 2], [None] * 2], 'flat underside')]
    s['load_text'] = f'{n(kg)} kg pulling straight up in the pin hole, shared by both cheeks. The base plate is held at its two screws.'
    return s


def fork_ref(k, s, r):
    p = s['params']
    W, g, H, w = p['width'] / 2, p['gap'] / 2, p['height'], r['wide'] / 2
    return [box(k, *s['size']['x'], *s['size']['y'], 0, r['base']), box(k, -w, w, -W, -g, 0, H), box(k, -w, w, g, W, 0, H)], []


# ----------------------------------------------------------------
def make(fam, params):
    s = FAMILIES[fam]['make'](params)
    s['title'], s['split'] = FAMILIES[fam]['title'], FAMILIES[fam]['split']
    return s


def reference(spec, kind, ref=None, holes=None):
    """A known-good program for this request. `ref` and `holes` can be replaced to make a wrong one on purpose."""
    solids, cuts = globals()[spec['family'] + '_ref'](kind, spec, ref or spec['ref'])
    shown = dict(spec, holes=spec['holes'] if holes is None else holes)
    return program(kind, solids, cuts + hole_rods(kind, shown))


def request_text(s):
    """The full request the model reads: the sentence, then everything that will be measured."""
    m = MATERIALS[s['material']]
    out = [s['says'], '', 'Shape (millimetres, z points up):'] + [f'- {x}' for x in s['parts']]
    if s['holes']:
        out += ['', 'Round holes, each straight through and with nothing in front of or behind them:']
        for h in s['holes']:
            others = [a for a in 'xyz' if a != h['axis']]
            out.append(f'- {h["what"]}: diameter {n(h["d"])}, along the {h["axis"]} axis, centre at '
                       + ', '.join(f'{a} = {n(v)}' for a, v in zip(others, h['at'])))
    for c in s['clear']:
        b = c['box']
        out += ['', f'Must stay empty ({c["what"]}): ' + ', '.join(f'{a} from {n(lo)} to {n(hi)}' for a, (lo, hi) in zip('xyz', b)) + '.']
    allowed = m['yield_'] / s['safety']
    out += ['', f'Material: {m["name"]}, density {m["density"] * 1e6:g} g per 1000 mm3. Bends for good at {m["yield_"]} N/mm2.',
            f'Load: {s["load_text"]}',
            f'Strength: the stress must stay under {allowed:.0f} N/mm2 (a safety factor of {n(s["safety"])}).']
    if s['bend']:
        out.append(f'Stiffness: it may bend at most {n(s["bend"])} mm.')
    if s['weight']:
        out.append(f'Weight: at most {n(s["weight"])} g.')
    return '\n'.join(out)

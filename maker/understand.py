"""Turns a person's own sentence into a measurable request.

The model only fills in a small form (which kind of part, how many kg, which sizes were said). Everything the person
did not say gets a sensible value that the page shows, so it can be changed before anything is made.
"""
import json, re

from maker import ask
from maker.families import FAMILIES, make
from maker.materials import MATERIALS

# kind: what it is in plain words, what "length" means for it, and its usual sizes (length, width, height, hole)
KINDS = {
    'wall_bracket': ('an L-shaped bracket on a wall that carries a shelf or something at its front end', 'how far it sticks out', dict(length=120, width=60, height=80, hole=6), 20),
    'peg_hook': ('a hook or peg on a wall for a coat, bag or tool', 'how far the peg sticks out', dict(length=70, width=40, height=80, hole=5), 10),
    'strap': ('a flat strap with a hole at each end that is pulled', 'distance between the two holes', dict(length=140, width=40, hole=12), 500),
    'bar': ('a flat bar or plank that lies on two supports and is loaded in the middle', 'length', dict(length=300, width=50), 80),
    'ceiling_plate': ('a flat plate screwed to a ceiling to hang something from', 'length', dict(length=100, width=100, hole=6), 40),
    'lifting_eye': ('a lifting eye: base plate with an upright tab with a hole, to lift something up', 'length of the base plate', dict(length=110, width=70, height=70, hole=9), 200),
    'lever': ('a flat lever or crank arm on a shaft, pulled at its far end', 'distance from the shaft to the far hole', dict(length=120, width=36, hole=8), 25),
    'post': ('a round post or pole standing on a round foot, pushed sideways at the top', 'diameter of the foot', dict(length=90, height=120, hole=7), 20),
    'pipe_bridge': ('a bridge, clamp or saddle over a pipe or cable that carries something on top', 'total length', dict(length=120, width=40, height=45, hole=7), 60),
    'step_bracket': ('a Z-shaped step bracket: screwed to the floor, with a raised shelf', 'total length', dict(length=110, width=60, height=50, hole=6), 25),
    'fork': ('a fork: two upright cheeks with a pin through them on a base plate', 'length of the base plate', dict(length=110, width=40, height=60, hole=9), 150),
}
LIMITS = dict(kg=(.5, 2000), length=(30, 500), width=(15, 300), height=(20, 400), hole=(3, 30))
WORDS = dict(steel=r'\bsteel\b', stainless=r'stainless|inox', aluminium=r'alumini?um|\balu\b', pla=r'print|plastic|\bpla\b')


def r1(x):
    return round(x * 2) / 2


def params(kind, kg, material, length, width=None, height=None, hole=None):
    """The full set of numbers for a kind of part, from the few a person would say."""
    L, W, H, d = length, width, height, hole
    p = {
        'wall_bracket': lambda: dict(width=W, height=H, reach=L, hole=d, hole_side=r1(.3 * W), hole_z=r1(.6 * H), bend=r1(max(1, L / 60))),
        'peg_hook': lambda: dict(width=W, height=H, reach=L, hole=d, hole_z=r1(H / 2 - max(1.6 * d, .12 * H)), bend=r1(max(1, L / 60))),
        'strap': lambda: dict(distance=L, width=W, hole=d, max_thick=r1(max(20, W * .6))),
        'bar': lambda: dict(length=L, width=W, max_thick=r1(max(40, L / 6)), bend=r1(max(1, L / 150))),
        'ceiling_plate': lambda: dict(length=L, width=W, hole=d, hole_x=r1(L / 2 - 1.7 * d), hole_y=r1(W / 2 - 1.7 * d), eye=r1(max(8, .1 * min(L, W))), max_thick=20, bend=1),
        'lifting_eye': lambda: dict(length=L, width=W, height=H, hole=d, hole_x=r1(L / 2 - 1.35 * d), hole_y=r1(W / 2 - 1.25 * d), eye=r1(.22 * H), eye_z=r1(.71 * H), safety=3),
        'lever': lambda: dict(distance=L, hub=W, bore=r1(.45 * W), end=r1(max(2.7 * d, .6 * W)), hole=d, max_thick=25, bend=r1(max(1, L / 120))),
        'post': lambda: dict(foot=L, height=H, hole=d, hole_at=r1((L / 2 - 1.35 * d) * .7071), bend=r1(max(1, H / 80))),
        'pipe_bridge': lambda: dict(length=L, width=W, height=H, gap=r1(.42 * L), gap_height=r1(.8 * H), hole=d, hole_x=r1(.4 * L), bend=1),
        'step_bracket': lambda: dict(foot=r1(.45 * L), length=L, width=W, height=H, hole=d, hole_x=r1(.18 * L), hole_y=r1(.3 * W), bend=r1(max(1, L / 60))),
        'fork': lambda: dict(length=L, width=W, height=H, gap=r1(W / 2), hole=d, hole_x=r1(L / 2 - 1.45 * d), pin=r1(H / 6), pin_z=r1(.75 * H), max_base=r1(.27 * H), safety=2.5),
    }[kind]()
    return dict(p, kg=kg, material=material, weight=None)


def spec_from(form):
    """A form (kind, kg, material, sizes) checked and turned into a request. Raises ValueError with a plain sentence."""
    kind = form.get('kind')
    if kind not in KINDS:
        raise ValueError('Part Maker does not know this kind of part.')
    usual, values = KINDS[kind][2], {}
    for k in usual:
        v = float(form.get(k) or usual[k])
        lo, hi = LIMITS[k]
        if not lo <= v <= hi:
            raise ValueError(f'The {k} must be between {lo} and {hi} mm.')
        values[k] = v
    kg = float(form.get('kg') or KINDS[kind][3])
    if not LIMITS['kg'][0] <= kg <= LIMITS['kg'][1]:
        raise ValueError('The load must be between 0.5 and 2000 kg.')
    material = form.get('material') if form.get('material') in MATERIALS else 'steel'
    if 'hole' in values and values['hole'] * 3 > min(values.get('width', 1e9), values['length']):
        raise ValueError('The holes are too big for a part this size.')
    return make(kind, params(kind, kg, material, **values))


def form_from(sentence, seed=1):
    """What the sentence says, as a form. Numbers the sentence does not contain are dropped, so nothing is made up."""
    listed = '\n'.join(f'- {k}: {v[0]}. "length" is the {v[1]}.' for k, v in KINDS.items())
    size = dict(type=['number', 'null'])
    form = dict(type='object', required=['kind', 'kg', 'length', 'width', 'height', 'hole'],
                properties=dict(kind=dict(type='string', enum=[*KINDS, 'none']), kg=size, length=size, width=size, height=size, hole=size))
    answer = ask.chat([dict(role='system', content='Fill in a form about a mechanical part someone wants. Kinds of part:\n' + listed
                            + '\n- none: anything else.\nkg is the load in kilograms. length, width, height and hole (its diameter) are in millimetres '
                              '(1 cm = 10 mm). Use null for every number the person did not say.'),
                       dict(role='user', content=sentence)], seed, form=form, temperature=0)
    out = json.loads(answer)
    text = sentence.lower().replace(',', '.')
    said = [float(x) for x in re.findall(r'\d+(?:\.\d+)?', text)]
    for k in ('kg', 'length', 'width', 'height', 'hole'):
        v, scales = out.get(k), ((1, 1000, .4536, .001, .4536) if k == 'kg' else (1, 10, 1000, 25.4))
        if v is not None and not any(abs(v - s * m) < .02 * abs(v) for s in said for m in scales):
            out[k] = None
    if out.get('kg') and out['kg'] >= 1000 and out['kg'] / 1000 in said and not re.search(r'\bton|\d\s*t\b', text):
        out['kg'] /= 1000
    if out['kind'] == 'post' and out.get('length') and not out.get('height') and re.search(r'\b(high|tall|height)\b', text):
        out['length'], out['height'] = None, out['length']  # "length" is the foot of a post
    sizes = re.findall(r'(\d+(?:\.\d+)?)\s*(mm|cm|m)\b', text)
    if out['kind'] != 'none' and len(sizes) == 1 and not any(out.get(k) for k in ('length', 'width', 'height', 'hole')):
        out['length'] = float(sizes[0][0]) * dict(mm=1, cm=10, m=1000)[sizes[0][1]]
    out['material'] = next((m for m in ('stainless', 'aluminium', 'pla', 'steel') if re.search(WORDS[m], text)), None)
    return out

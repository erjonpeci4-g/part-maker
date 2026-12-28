"""How well does the model fill in the form from a normal sentence?  python -m bench.sentences   (through the GPU queue)

24 sentences written by us, in the way people talk: other words, centimetres, missing numbers, and four things the app cannot make.
"""
import json
from pathlib import Path

from maker import ask
from maker.understand import form_from

S = [
    ('I need a bracket on the wall for a bookshelf, 20 cm deep, it has to carry 15 kilos', dict(kind='wall_bracket', kg=15, length=200)),
    ('L bracket in aluminium, sticks out 90 mm, holds 6 kg', dict(kind='wall_bracket', kg=6, length=90, material='aluminium')),
    ('something on the wall to hang my heavy winter coat, about 5 kg', dict(kind='peg_hook', kg=5)),
    ('a printed hook for headphones, peg 6 cm long, 1 kg', dict(kind='peg_hook', kg=1, length=60, material='pla')),
    ('steel hook for a 12 kg tool bag', dict(kind='peg_hook', kg=12, material='steel')),
    ('flat steel strap with two bolt holes 15 cm apart that can take a pull of 800 kg', dict(kind='strap', kg=800, length=150, material='steel')),
    ('a strap to tie two beams together, 1 tonne of pull', dict(kind='strap', kg=1000)),
    ('a bar across a 40 cm gap that I can step on, I weigh 95 kg', dict(kind='bar', kg=95, length=400)),
    ('small plank of aluminium resting on two supports, 25 cm long, 30 kg in the middle', dict(kind='bar', kg=30, length=250, material='aluminium')),
    ('plate on the ceiling to hang a 30 kg punching bag from', dict(kind='ceiling_plate', kg=30)),
    ('ceiling mount for a lamp of 4 kg, 10 cm by 10 cm, 3d printed', dict(kind='ceiling_plate', kg=4, length=100, width=100, material='pla')),
    ('a lifting eye to bolt on a machine that weighs 400 kg', dict(kind='lifting_eye', kg=400)),
    ('steel eye with a base plate for hoisting 150 kg', dict(kind='lifting_eye', kg=150, material='steel')),
    ('crank arm 14 cm long, pulled with 20 kg at the end', dict(kind='lever', kg=20, length=140)),
    ('a stainless lever that sits on a shaft, 10 cm to the end hole, 15 kg', dict(kind='lever', kg=15, length=100, material='stainless')),
    ('a post on the floor 30 cm high that does not bend when someone leans on it with 25 kg', dict(kind='post', kg=25, height=300)),
    ('round pole on a round foot, aluminium, 15 cm tall, 5 kg from the side', dict(kind='post', kg=5, height=150, material='aluminium')),
    ('a cover bridge over a water pipe so I can put a 60 kg box on it', dict(kind='pipe_bridge', kg=60)),
    ('raised shelf bracket screwed to the floor, Z shape, 20 kg', dict(kind='step_bracket', kg=20)),
    ('a fork with a pin through two cheeks, pulled up with 90 kg, stainless steel', dict(kind='fork', kg=90, material='stainless')),
    ('a gear with 24 teeth', dict(kind='none')),
    ('a coffee mug for 300 ml', dict(kind='none')),
    ('a spring for my door', dict(kind='none')),
    ('what is the weather today', dict(kind='none')),
]

# Written after the first 24 had been used to fix the form, and never used for fixing.
NEW = [
    ('wall bracket for a microwave, 18 kilos, 35 cm deep', dict(kind='wall_bracket', kg=18, length=350)),
    ('plastic hook for keys, half a kilo is enough, 4 cm peg', dict(kind='peg_hook', length=40, material='pla')),
    ('metal strip, holes 90 mm apart, pulled with 450 kg', dict(kind='strap', kg=450, length=90)),
    ('steel bar over a gap of 60 cm for a 70 kg person', dict(kind='bar', kg=70, length=600, material='steel')),
    ('aluminium ceiling plate for a swing chair, 110 kg', dict(kind='ceiling_plate', kg=110, material='aluminium')),
    ('something to lift an engine of 250 kg with a crane hook', dict(kind='lifting_eye', kg=250)),
    ('pedal crank 17 cm, 60 kg at the end', dict(kind='lever', kg=60, length=170)),
    ('short round pole on the ground 200 mm tall, pushed with 15 kg', dict(kind='post', kg=15, height=200)),
    ('saddle over a cable that a 90 kg person can step on', dict(kind='pipe_bridge', kg=90)),
    ('Z bracket for a raised floor, 35 kg, stainless', dict(kind='step_bracket', kg=35, material='stainless')),
    ('two cheeks with a pin to pull 120 kg upwards', dict(kind='fork', kg=120)),
    ('a wooden chair', dict(kind='none')),
]

if __name__ == '__main__':
    import sys
    rows, new = [], 'new' in sys.argv
    for s, want in NEW if new else S:
        got = form_from(s)
        said = {k: v for k, v in got.items() if v is not None}
        wrong = [k for k in want if got.get(k) != want[k]] + ([k for k in said if k not in want] if want['kind'] != 'none' else [])
        rows.append(dict(sentence=s, want=want, got=said, wrong=wrong))
        print('ok ' if not wrong else 'BAD', s, '' if not wrong else (wrong, said), flush=True)
    out = dict(sentences=len(rows), kind_right=sum('kind' not in r['wrong'] for r in rows), all_right=sum(not r['wrong'] for r in rows), rows=rows)
    Path(__file__).parent.parent.joinpath(f'results/sentences{"-new" if new else ""}.json').write_text(json.dumps(out, indent=1))
    print({k: v for k, v in out.items() if k != 'rows'})
    ask.unload()

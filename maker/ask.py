"""Talks to the local model (Ollama) and holds the prompts. The same wording is used for CadQuery and OpenSCAD."""
import json, re, threading, urllib.request

MODEL = 'qwen2.5-coder:7b'
URL = 'http://127.0.0.1:11434'
LOCK = threading.Lock()  # one question at a time, so the same seed gives the same answer
OPTIONS = dict(temperature=0.6, top_p=0.95, num_ctx=6144, num_predict=1100)

HOW = {
    'cadquery': '''You write CadQuery programs (Python) for simple mechanical parts. Millimetres, z points up.
Build every piece from these three patterns, with plain numbers worked out from the request:

import cadquery as cq
# a block from (x0, y0, z0) to (x1, y1, z1)
block = cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))
# a round bar of radius r that starts at point (x, y, z) and runs for a length in a direction
bar = cq.Workplane("XY").add(cq.Solid.makeCylinder(r, length, cq.Vector(x, y, z), cq.Vector(0, 0, 1)))
# join with a.union(b), cut away with a.cut(b)

Example. Request: a block with x from -20 to 20, y from 0 to 30, z from 0 to 8, and a hole of diameter 6 along the y axis at x = 5, z = 4.
```python
import cadquery as cq
block = cq.Workplane("XY").box(40, 30, 8, centered=False).translate((-20, 0, 0))
hole = cq.Workplane("XY").add(cq.Solid.makeCylinder(3, 40, cq.Vector(5, -5, 4), cq.Vector(0, 1, 0)))
result = block.cut(hole)
```
The finished part must be one connected body in a variable called result. Do not export or show anything.''',
    'openscad': '''You write OpenSCAD programs for simple mechanical parts. Millimetres, z points up.
Build every piece from these three patterns, with plain numbers worked out from the request:

// a block from (x0, y0, z0) to (x1, y1, z1)
translate([x0, y0, z0]) cube([x1 - x0, y1 - y0, z1 - z0]);
// a round bar of diameter d and length h that starts at point (x, y, z): along z, along x, and along y
translate([x, y, z]) cylinder(h = h, d = d);
translate([x, y, z]) rotate([0, 90, 0]) cylinder(h = h, d = d);
translate([x, y, z]) rotate([-90, 0, 0]) cylinder(h = h, d = d);
// join with union() { ... }, cut away with difference() { first; the rest; }

Example. Request: a block with x from -20 to 20, y from 0 to 30, z from 0 to 8, and a hole of diameter 6 along the y axis at x = 5, z = 4.
```openscad
difference() {
  translate([-20, 0, 0]) cube([40, 30, 8]);
  translate([5, -5, 4]) rotate([-90, 0, 0]) cylinder(h = 40, d = 6);
}
```
The finished part must be one connected body.''',
}
RULES = '''
Rules: pieces that belong together must touch or overlap. Cut the holes last, longer than the part, so they go right through.
Choose thicknesses that are strong enough for the load but stay under the weight limit.
Answer with one short comment line about the thicknesses you chose and why, then the whole program in one code block, nothing else.'''


def chat(messages, seed, model=None, form=None, **options):
    body = dict(model=model or MODEL, messages=messages, stream=False, keep_alive='10m', options=dict(OPTIONS, seed=seed, **options))
    if form:
        body['format'] = form
    with LOCK:
        req = urllib.request.Request(URL + '/api/chat', json.dumps(body).encode(), {'Content-Type': 'application/json'})
        with urllib.request.urlopen(req, timeout=600) as r:
            return json.loads(r.read())['message']['content']


def unload(model=None):
    urllib.request.urlopen(urllib.request.Request(URL + '/api/generate', json.dumps(dict(model=model or MODEL, keep_alive=0)).encode()), timeout=60).read()


def models():
    try:
        return [m['name'] for m in json.loads(urllib.request.urlopen(URL + '/api/tags', timeout=10).read())['models']]
    except OSError:
        return None


def code_in(answer):
    blocks = re.findall(r'```[a-zA-Z]*\s*\n(.*?)(?:```|$)', answer, re.S)
    return (max(blocks, key=len) if blocks else answer).strip() + '\n'


def first_question(request, language):
    return [dict(role='system', content=HOW[language] + '\n' + RULES), dict(role='user', content=request)]


def findings(report):
    """What the checks found, in words, for the model. Only facts the checks measured."""
    out = []
    for name, c in report['checks'].items():
        out += [f'- {name}: FAILED. {p}.' for p in c['problems']] if not c['ok'] else [f'- {name}: ok.']
    sim = report.get('sim')
    if sim and report['checks']['strength']['ok']:
        out.append(f'- For information: the highest stress is {sim["stress"]:.0f} N/mm2 of {sim["allowed"]:.0f} allowed.')
    if 'weight' in report and report['checks']['weight']['ok']:
        out.append(f'- For information: it weighs {report["weight"]:.1f} g.')
    if not sim and 'size' in report['checks'] and not all(c['ok'] for c in report['checks'].values()):
        out.append('- The strength was not calculated yet, because the shape is not right.')
    return '\n'.join(out)


def repair_question(request, language, code, report):
    """The request, the last program and what was wrong with it. Older tries are left out, to keep the question short."""
    lang = 'python' if language == 'cadquery' else 'openscad'
    return first_question(request, language) + [
        dict(role='assistant', content=f'```{lang}\n{code.strip()}\n```'),
        dict(role='user', content='The part was built, measured and put under its load in a simulation:\n' + findings(report)
             + '\n\nFix what failed and keep what is ok. In bending, stress falls with the square of the thickness, so 1.4 times thicker means half the stress. '
               'If it is too heavy, make thinner the places that carry little load. Give the whole corrected program.')]

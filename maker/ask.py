"""Talks to the local model (Ollama) and holds the prompts. The same wording is used for CadQuery and OpenSCAD."""
import json, re, threading, urllib.request

MODEL = 'qwen2.5-coder:7b'
URL = 'http://127.0.0.1:11434'
LOCK = threading.Lock()  # one question at a time, so the same seed gives the same answer
OPTIONS = dict(temperature=0.6, top_p=0.95, num_ctx=4096, num_predict=800)

# Put in front of every program. The model places pieces by their start and end, which is how the requests describe them.
TOOLBOX = {
    'cadquery': '''import cadquery as cq

def block(x0, x1, y0, y1, z0, z1):
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))

def rod_x(d, y, z, x0, x1):
    return cq.Workplane("XY").add(cq.Solid.makeCylinder(d / 2, x1 - x0, cq.Vector(x0, y, z), cq.Vector(1, 0, 0)))

def rod_y(d, x, z, y0, y1):
    return cq.Workplane("XY").add(cq.Solid.makeCylinder(d / 2, y1 - y0, cq.Vector(x, y0, z), cq.Vector(0, 1, 0)))

def rod_z(d, x, y, z0, z1):
    return cq.Workplane("XY").add(cq.Solid.makeCylinder(d / 2, z1 - z0, cq.Vector(x, y, z0), cq.Vector(0, 0, 1)))

''',
    'openscad': '''module block(x0, x1, y0, y1, z0, z1) translate([x0, y0, z0]) cube([x1 - x0, y1 - y0, z1 - z0]);
module rod_x(d, y, z, x0, x1) translate([x0, y, z]) rotate([0, 90, 0]) cylinder(d = d, h = x1 - x0);
module rod_y(d, x, z, y0, y1) translate([x, y0, z]) rotate([-90, 0, 0]) cylinder(d = d, h = y1 - y0);
module rod_z(d, x, y, z0, z1) translate([x, y, z0]) cylinder(d = d, h = z1 - z0);

''',
}
EXAMPLE = {
    'cadquery': '''```python
# side wall: 4 mm thick, so x from 26 to 30
wall = block(26, 30, 0, 40, 0, 25)
# floor: 5 mm thick, so z from 0 to 5
floor = block(-30, 30, 0, 40, 0, 5)
result = wall.union(floor)
# hole along z through the floor, cut from below to above
result = result.cut(rod_z(6, -10, 20, -1, 26))
# hole along x through the wall, cut through the whole part
result = result.cut(rod_x(8, 20, 15, -31, 31))
```''',
    'openscad': '''```openscad
difference() {
  union() {
    // side wall: 4 mm thick, so x from 26 to 30
    block(26, 30, 0, 40, 0, 25);
    // floor: 5 mm thick, so z from 0 to 5
    block(-30, 30, 0, 40, 0, 5);
  }
  // hole along z through the floor, cut from below to above
  rod_z(6, -10, 20, -1, 26);
  // hole along x through the wall, cut through the whole part
  rod_x(8, 20, 15, -31, 31);
}
```''',
}
HOW = {k: f'''You are a mechanical designer who writes {name} programs. Millimetres, z points up.
These helpers are already defined. Use them for every piece and every hole:
block(x0, x1, y0, y1, z0, z1)   a block from x0 to x1, y0 to y1 and z0 to z1
rod_x(d, y, z, x0, x1)   a round bar of diameter d along x, its centre at y, z, from x0 to x1
rod_y(d, x, z, y0, y1)   a round bar of diameter d along y, its centre at x, z, from y0 to y1
rod_z(d, x, y, z0, z1)   a round bar of diameter d along z, its centre at x, y, from z0 to z1

Example. Request: a tray corner. A floor lying on z = 0 that covers x from -30 to 30 and y from 0 to 40. A side wall whose outer face lies on x = 30, from z = 0 to z = 25, y from 0 to 40. A hole of diameter 6 along z at x = -10, y = 20 and a hole of diameter 8 along x at y = 20, z = 15.
{EXAMPLE[k]}

Rules:
- First write one or two sentences: which thicknesses you choose, so that it is strong enough for the load and under the weight limit.
- Then write the program in one code block. Only plain numbers in the helper calls, worked out from the request. No formulas, no checks, no prints.
- One comment line per piece with where it starts and ends.
- Pieces must touch or overlap so that the part is one connected body. Cut the holes last, longer than the whole part.
- {end}''' for k, name, end in (('cadquery', 'CadQuery (Python)', 'The finished part must be in a variable called result.'),
                               ('openscad', 'OpenSCAD', 'The program is one difference() with a union() in it, or a union() alone.'))}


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


def program(code, language):
    """What is really run: the helpers and the model's own lines."""
    return TOOLBOX[language] + code


def first_question(request, language):
    return [dict(role='system', content=HOW[language]), dict(role='user', content=request)]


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

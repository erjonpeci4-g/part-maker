"""Talks to the local model (Ollama) and holds the prompts. The same wording is used for CadQuery and OpenSCAD."""
import json, math, re, threading, urllib.request

MODEL = 'qwen2.5-coder:7b'
URL = 'http://127.0.0.1:11434'
LOCK = threading.Lock()  # one question at a time, so the same seed gives the same answer
OPTIONS = dict(temperature=0.6, top_p=0.95, num_ctx=4096, num_predict=800)

# Put in front of every program. The model places pieces by their start and end, which is how the requests describe them.
TOOLBOX = {
    'cadquery': '''import cadquery as cq

def spans(what, **ends):
    for a in "xyz":
        if a + "0" in ends and ends[a + "1"] <= ends[a + "0"]:
            raise ValueError(f"{what} has no thickness along {a}: {a}0 = {ends[a + '0']:g} and {a}1 = {ends[a + '1']:g}, but {a}1 must be larger than {a}0")

def block(x0, x1, y0, y1, z0, z1):
    spans(f"block({x0:g}, {x1:g}, {y0:g}, {y1:g}, {z0:g}, {z1:g})", x0=x0, x1=x1, y0=y0, y1=y1, z0=z0, z1=z1)
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))

def rod_x(d, y, z, x0, x1):
    spans("rod_x", x0=x0, x1=x1)
    return cq.Workplane("XY").add(cq.Solid.makeCylinder(d / 2, x1 - x0, cq.Vector(x0, y, z), cq.Vector(1, 0, 0)))

def rod_y(d, x, z, y0, y1):
    spans("rod_y", y0=y0, y1=y1)
    return cq.Workplane("XY").add(cq.Solid.makeCylinder(d / 2, y1 - y0, cq.Vector(x, y0, z), cq.Vector(0, 1, 0)))

def rod_z(d, x, y, z0, z1):
    spans("rod_z", z0=z0, z1=z1)
    return cq.Workplane("XY").add(cq.Solid.makeCylinder(d / 2, z1 - z0, cq.Vector(x, y, z0), cq.Vector(0, 0, 1)))

''',
    'openscad': '''module spans(what, a, a0, a1) assert(a1 > a0, str(what, " has no thickness along ", a, ": ", a, "0 = ", a0, " and ", a, "1 = ", a1, ", but ", a, "1 must be larger than ", a, "0"));
module block(x0, x1, y0, y1, z0, z1) {
  w = str("block(", x0, ", ", x1, ", ", y0, ", ", y1, ", ", z0, ", ", z1, ")");
  spans(w, "x", x0, x1); spans(w, "y", y0, y1); spans(w, "z", z0, z1);
  translate([x0, y0, z0]) cube([x1 - x0, y1 - y0, z1 - z0]);
}
module rod_x(d, y, z, x0, x1) { spans("rod_x", "x", x0, x1); translate([x0, y, z]) rotate([0, 90, 0]) cylinder(d = d, h = x1 - x0); }
module rod_y(d, x, z, y0, y1) { spans("rod_y", "y", y0, y1); translate([x, y0, z]) rotate([-90, 0, 0]) cylinder(d = d, h = y1 - y0); }
module rod_z(d, x, y, z0, z1) { spans("rod_z", "z", z0, z1); translate([x, y, z0]) cylinder(d = d, h = z1 - z0); }

''',
}
EXAMPLE = {
    'cadquery': '''```python
# side wall: 4 mm thick, so x from 26 to 30
wall = block(26, 30, 0, 40, 0, 25)
# floor: 5 mm thick, so z from 0 to 5
floor = block(-30, 30, 0, 40, 0, 5)
# ledge: its top face lies on z = 25 and it is 3 mm thick, so z from 22 to 25
ledge = block(12, 30, 0, 40, 22, 25)
result = wall.union(floor).union(ledge)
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
    // ledge: its top face lies on z = 25 and it is 3 mm thick, so z from 22 to 25
    block(12, 30, 0, 40, 22, 25);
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

Example. Request: a tray corner. A floor lying on z = 0 that covers x from -30 to 30 and y from 0 to 40. A side wall whose outer face lies on x = 30, from z = 0 to z = 25, y from 0 to 40. A ledge whose top face lies on z = 25, from x = 12 to the wall. A hole of diameter 6 along z at x = -10, y = 20 and a hole of diameter 8 along x at y = 20, z = 15.
{EXAMPLE[k]}

Rules:
- First write one sentence: which thicknesses you choose. Do not calculate stress or weight, the part will be measured afterwards.
- Then write the program in one code block. Only plain numbers in the helper calls, worked out from the request. No formulas, no checks, no prints.
- One comment line per piece with where it starts and ends.
- A request names only one face of a piece ("lies on x = 0"). Add the thickness on the inside, so the part never gets larger than the request says: a back face on x = 0 gives x from 0 to 6, a top face on z = 50 gives z from 44 to 50, both for 6 mm. The start and end must never be the same number.
- Only the pieces and holes in the request. Never draw the load, screws or supports.
- Pieces must touch or overlap so that the part is one connected body. Cut the holes last, longer than the whole part.
- {end}''' for k, name, end in (('cadquery', 'CadQuery (Python)', 'The finished part must be in a variable called result.'),
                               ('openscad', 'OpenSCAD', 'The program is one difference(). Its first child is a union() with every piece in it, and after that come the holes: everything after the union() is cut away.'))}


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
    """The program in an answer, or '' when there is none."""
    blocks = re.findall(r'```[a-zA-Z]*\s*\n(.*?)(?:```|$)', answer, re.S)
    code = max(blocks, key=len) if blocks else answer if re.search(r'\w\(.*\)', answer) else ''
    return code.strip() + '\n' if code.strip() else ''


def program(code, language):
    """What is really run: the helpers and the model's own lines."""
    return TOOLBOX[language] + code


def first_question(request, language):
    return [dict(role='system', content=HOW[language]), dict(role='user', content=request)]


def findings(report):
    """What the checks found, in words, for the model. Only facts the checks measured, and simple rules worked out from them:
    nothing here knows the good answer."""
    out, checks = [], report['checks']
    bad = {name for name, c in checks.items() if not c['ok']}
    for name, c in checks.items():
        out += [f'- {name}: FAILED. {p.rstrip(".")}.' for p in c['problems']] or [f'- {name}: ok.']
    sim, weight = report.get('sim'), checks.get('weight')
    tips = []
    for a, lo, hi, c, d in re.findall(r'along (\w) the part covers (-?[\d.]+) to (-?[\d.]+), but it must (?:cover|start at) (-?[\d.]+) (?:to|and end at) (-?[\d.]+)',
                                      ' '.join(checks.get('size', {}).get('problems', []))):
        lo, hi, c, d = map(float, (lo, hi, c, d))
        most = 'at most' in ' '.join(p for p in checks['size']['problems'] if p.startswith(f'along {a}'))
        if hi > d + .5:
            tips.append(f'No piece may go above {a} = {d:g}. The piece that now ends at {a} = {hi:g} must end at {a} = {d:g} and start at {d:g} minus its thickness.')
        if lo < c - .5:
            tips.append(f'No piece may go below {a} = {c:g}. The piece that now starts at {a} = {lo:g} must start at {a} = {c:g}.')
        if hi < d - .5 and not most:
            tips.append(f'One piece must reach {a} = {d:g}, but now nothing goes further than {a} = {hi:g}.')
        if lo > c + .5:
            tips.append(f'One piece must start at {a} = {c:g}, but now nothing starts before {a} = {lo:g}.')
    if 'holes' in bad:
        tips.append('Cut every hole out of the part, with a rod that starts before the part and ends behind it.')
    if 'weight' in bad:
        have, limit = (float(x) for x in re.findall(r'([\d.]+) g', weight['problems'][0]))
        tips.append(f'Too heavy: only {limit / have:.2f} of the material may stay. Make the thicknesses about {limit / have * .95:.2f} times what they are now.')
    if sim and bad & {'strength', 'stiffness'}:
        need = math.sqrt(max(1, sim['stress'] / sim['allowed']))
        if 'stiffness' in bad:
            has, may = (float(x) for x in re.findall(r'([\d.]+) mm', checks['stiffness']['problems'][0]))
            need = max(need, (has / may) ** (1 / 3))
        tips.append(f'Too weak: the piece that is overloaded must be about {need * 1.05:.2f} times as thick as now.')
        if 'weight' in bad:
            tips.append('Make only the overloaded piece thicker, and the other pieces thinner.')
    if sim and 'strength' not in bad:
        out.append(f'- For information: the highest stress is {sim["stress"]:.0f} N/mm2 of {sim["allowed"]:.0f} allowed.')
    if 'weight' in report and 'weight' not in bad:
        out.append(f'- For information: it weighs {report["weight"]:.1f} g.')
    if not sim and 'size' in checks and bad:
        out.append('- The strength was not calculated yet, because the shape is not right.')
    if tips:
        out += ['', 'What to change:'] + ['- ' + t for t in tips]
    return '\n'.join(out)


def repair_question(request, language, code, report):
    """The request, the last program and what was wrong with it. Older tries are left out, to keep the question short.
    The program is quoted in the question and not given as the model's own answer: it then changes it more readily."""
    lang = 'python' if language == 'cadquery' else 'openscad'
    return first_question(f'{request}\n\nThis program was tried:\n```{lang}\n{code.strip()}\n```\n'
                          f'The part was built, measured and put under its load in a simulation:\n{findings(report)}\n\n'
                          'Say in one sentence which numbers you change, then always give the whole corrected program in a code block. Keep what is ok.', language)

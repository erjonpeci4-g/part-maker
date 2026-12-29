"""The app: serves the page, the ready-made examples and, when Docker and Ollama are running, makes new parts.

Only Python's own library is needed. Model-written code runs in locked containers (maker/sandbox.py), never here.
"""
import json, queue, re, threading, time, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from maker import ask, sandbox, understand
from maker.families import FAMILIES, request_text
from maker.loop import TRIES, one_try, score
from maker.materials import MATERIALS

HERE = Path(__file__).resolve().parent
PORT = 8042
JOBS = HERE / 'work/app'
TYPES = {'.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.json': 'application/json', '.woff2': 'font/woff2',
         '.step': 'application/step', '.stl': 'model/stl', '.py': 'text/plain; charset=utf-8', '.scad': 'text/plain; charset=utf-8'}
jobs, waiting = {}, queue.Queue()
tools = dict(checked=0, missing='')


def missing():
    """'' when new parts can be made here, otherwise what is not running."""
    if time.time() - tools['checked'] > 15:
        have = ask.models()
        tools['missing'] = ('Ollama is not running' if have is None else
                            f'the model {ask.MODEL} is not downloaded yet' if ask.MODEL not in have else sandbox.ready())
        tools['checked'] = time.time()
    return tools['missing']


def summary(report):
    """What the page needs from a report."""
    out = {k: report[k] for k in ('passed', 'weight') if k in report}
    out['failed'] = [dict(check=k, problems=c['problems']) for k, c in report['checks'].items() if not c['ok']]
    if 'sim' in report:
        out['sim'] = {k: report['sim'][k] for k in ('stress', 'allowed', 'factor', 'bend', 'at')}
    return out


def about(spec):
    """The request, for the page: the sentence, what is measured, and where it is held and loaded."""
    where = dict(held=spec['held']['kind'], face=spec['held'].get('face'), push='box' in spec['load'])
    if spec['held']['kind'] != 'rest':
        where['screws'] = [dict(spec['holes'][i], bore=spec['held']['kind'] == 'bore') for i in spec['held']['holes']]
    load = spec['load']
    if 'box' in load:
        spot = [(max(lo, spec['size'][a][0]) + min(hi, spec['size'][a][1])) / 2 for a, (lo, hi) in zip('xyz', load['box'])]
    else:
        h = spec['holes'][load['hole' if 'hole' in load else 'ring']]
        spot = [0, 0, 0]
        for i, v in zip([i for i in range(3) if 'xyz'[i] != h['axis']], h['at']):
            spot[i] = v
    return dict(says=re.sub(r'^A (?=[aeio])', 'An ', spec['says']), title=spec['title'], kg=spec['kg'], material=MATERIALS[spec['material']]['name'], size=spec['size'], free=list(spec['free']),
                holes=len(spec['holes']), safety=spec['safety'], bend=spec['bend'], limit=spec['weight'], spot=spot, force=spec['force'], text=request_text(spec), **where)


def worker():
    shop = sandbox.Workshop(JOBS, cpus='2')
    while True:
        job = jobs[waiting.get()]
        try:
            before = None
            for n in range(TRIES):
                job['doing'] = 'The model is writing the part' if n == 0 else 'The model is fixing it'
                r = one_try(job['spec'], 'cadquery', job['seed'], n, 'loop', before, shop, JOBS / job['id'] / str(n + 1))
                job['tries'].append(dict(summary(r['report']), code=ask.program(r['code'], 'cadquery'), files=f'/made/{job["id"]}/{n + 1}/'))
                before = r['next']
                if r['report']['passed']:
                    break
            job['state'] = 'done'
        except Exception as e:
            job.update(state='failed', error=f'It stopped: {e}'[:300])
            tools['checked'] = 0
        job['doing'] = ''


class Page(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, data, code=200, kind='application/json', name=None):
        data = data if isinstance(data, bytes) else json.dumps(data).encode()
        self.send_response(code)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-cache')
        self.send_header('X-Content-Type-Options', 'nosniff')
        if name:
            self.send_header('Content-Disposition', f'attachment; filename="{name}"')
        self.end_headers()
        self.wfile.write(data)

    def own(self):
        """Other websites open in the same browser cannot use this app."""
        ok = (f'127.0.0.1:{PORT}', f'localhost:{PORT}')
        origin = self.headers.get('Origin')
        return self.headers.get('Host') in ok and (not origin or origin.split('//')[-1] in ok)

    def do_GET(self):
        path = self.path.split('?')[0]
        if not self.own():
            return self.reply(dict(error='no'), 403)
        if path == '/':
            return self.file(HERE / 'app/page.html')
        if path == '/api/state':
            examples = json.loads((HERE / 'app/examples/list.json').read_text('utf8')) if (HERE / 'app/examples/list.json').exists() else []
            kinds = {k: dict(title=FAMILIES[k]['title'], length=v[1], sizes=v[2], kg=v[3]) for k, v in understand.KINDS.items()}
            return self.reply(dict(examples=examples, kinds=kinds, materials={k: m['name'] for k, m in MATERIALS.items()}, tries=TRIES))
        if path == '/api/tools':
            return self.reply(dict(missing=missing()))
        if path.startswith('/api/job/'):
            job = jobs.get(path.split('/')[-1])
            return self.reply({k: v for k, v in job.items() if k != 'spec'} if job else dict(error='This part is gone.'), 200 if job else 404)
        m = re.fullmatch(r'/(lib|examples)/([\w./-]+)', path)
        if m and '..' not in path:
            return self.file(HERE / 'app' / m[1] / m[2])
        m = re.fullmatch(r'/made/([0-9a-f]{12})/(\d)/(view\.json|part\.step|part\.stl)', path)
        if m:
            return self.file(JOBS / m[1] / m[2] / m[3])
        self.reply(dict(error='not found'), 404)

    def file(self, path):
        if not path.is_file():
            return self.reply(dict(error='not found'), 404)
        self.reply(path.read_bytes(), kind=TYPES.get(path.suffix, 'application/octet-stream'), name=path.name if path.suffix in ('.step', '.stl') else None)

    def do_POST(self):
        if not self.own() or self.headers.get('Content-Type') != 'application/json':
            return self.reply(dict(error='no'), 403)
        try:
            form = json.loads(self.rfile.read(min(int(self.headers.get('Content-Length', 0)), 20000)))
            if missing():
                raise ValueError(f'New parts cannot be made right now: {missing()}.')
            if self.path == '/api/understand':
                sentence = str(form.get('sentence', ''))[:600].strip()
                if not sentence:
                    raise ValueError('Write what the part should do first.')
                return self.reply(understand.form_from(sentence))
            if self.path == '/api/make':
                spec = understand.spec_from(form)
                job = dict(id=uuid.uuid4().hex[:12], state='working', doing='Waiting', tries=[], about=about(spec), spec=spec, seed=int(form.get('seed') or 1))
                jobs[job['id']] = job
                waiting.put(job['id'])
                return self.reply(dict(id=job['id'], about=job['about']))
            self.reply(dict(error='not found'), 404)
        except (ValueError, TypeError) as e:
            self.reply(dict(error=str(e)), 400)
        except OSError:
            tools['checked'] = 0
            self.reply(dict(error='The model did not answer. Is Ollama still running?'), 502)


if __name__ == '__main__':
    threading.Thread(target=worker, daemon=True).start()
    print(f'Part Maker: http://127.0.0.1:{PORT}')
    ThreadingHTTPServer(('127.0.0.1', PORT), Page).serve_forever()

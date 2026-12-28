"""Step 1, inside a locked container: run the model's program and hand back the shape it made. Nothing is judged here.

The container has no network, no writable folder and no view of any other part. CadQuery is loaded once; every program then
gets its own copy of the process (fork), with a limit on processor time and memory. Afterwards everything the program may
have left behind is killed and wiped. Programs come in and shapes go out as lines of JSON.
"""
import base64, ctypes, json, os, re, resource, select, shutil, signal, subprocess, sys, tempfile, traceback
from pathlib import Path

from maker.build_save import save

SECONDS = 120  # of processor time, a few seconds' worth on a quiet laptop. Waiting for a busy one does not count.
MEMORY = 1200 * 2 ** 20  # on top of what CadQuery itself takes


def out_of_time(*_):
    signal.signal(signal.SIGXCPU, signal.SIG_IGN)  # it is sent again every second
    raise TimeoutError('the program did not finish in time')


def run_cadquery(code):
    import cadquery as cq
    space = {}
    exec(compile(code, 'code.py', 'exec'), space)
    if 'result' not in space:
        raise ValueError('The program must store the finished part in a variable called result.')
    result = space['result']
    if isinstance(result, cq.Assembly):
        result = result.toCompound()
    things = result.vals() if isinstance(result, cq.Workplane) else [result]
    solids = [s for t in things if isinstance(t, cq.Shape) for s in t.Solids()]
    if not solids:
        raise ValueError('result holds no solid body.')
    cq.Compound.makeCompound(solids).exportBrep('raw.brep')
    return 'raw.brep'


def run_openscad(code):
    # Roundness is a drawing setting, not a design choice, so it is the same for everyone.
    code = '$fa = 8; $fs = 1;\n' + re.sub(r'\$f[nas]\s*=\s*[\w.]+\s*;', '', re.sub(r',\s*\$f[nas]\s*=\s*[\w.]+', '', code))
    Path('clean.scad').write_text(code, 'utf8')
    r = subprocess.run(['openscad', '-o', 'raw.stl', 'clean.scad'], capture_output=True, text=True)
    if r.returncode or not Path('raw.stl').exists():
        lines = [x for x in r.stderr.splitlines() if 'ERROR' in x or 'WARNING' in x or 'empty' in x]
        raise ValueError(' '.join(lines[:3]).replace('../', '') or r.stderr[-300:] or 'the program did not finish')
    return 'raw.stl'


def make(code, language):
    """Runs one program in the current folder. {ok, file, data} or {ok, error}."""
    try:
        name = run_cadquery(code) if language == 'cadquery' else run_openscad(code)
        return dict(ok=True, file=name, data=base64.b64encode(Path(name).read_bytes()).decode())
    except BaseException as e:
        spots = [f.lineno for f in traceback.extract_tb(e.__traceback__) if f.filename == 'code.py']
        line = getattr(e, 'lineno', None) if isinstance(e, SyntaxError) else (spots[-1] if spots else None)
        return dict(ok=False, error=f'{type(e).__name__}: {e}'[:400] + (f' (line {line})' if line else ''))


def apart(code, language):
    """The same, in a throwaway process."""
    back, out = os.pipe()
    child = os.fork()
    if child == 0:
        os.setsid()
        os.close(back)
        nothing = os.open(os.devnull, os.O_RDWR)
        for f in (0, 1, 2):
            os.dup2(nothing, f)
        os.chdir(tempfile.mkdtemp())
        used = resource.getrusage(resource.RUSAGE_SELF)
        limit = int(used.ru_utime + used.ru_stime) + SECONDS
        signal.signal(signal.SIGXCPU, out_of_time)
        resource.setrlimit(resource.RLIMIT_CPU, (limit, limit + 10))
        now = int(Path('/proc/self/statm').read_text().split()[0]) * resource.getpagesize()
        resource.setrlimit(resource.RLIMIT_AS, (now + MEMORY, now + MEMORY))
        with os.fdopen(out, 'w') as f:
            f.write(json.dumps(make(code, language)) + '\n')
        os._exit(0)
    os.close(out)
    answer = b''
    while True:  # until the answer is complete or the process is gone, even if it left something running that holds the line open
        gone = os.waitpid(child, os.WNOHANG)[0]
        while select.select([back], [], [], 0 if gone else .1)[0]:
            piece = os.read(back, 1 << 20)
            answer += piece
            if not piece:
                break
        if gone or answer.endswith(b'\n'):
            break
    os.close(back)
    try:
        os.kill(-1, signal.SIGKILL)  # this is process 1 of the container, so this reaches everything else in it
    except ProcessLookupError:
        pass
    try:
        while True:
            os.wait()
    except ChildProcessError:
        pass
    for p in Path('/tmp').iterdir():
        shutil.rmtree(p, ignore_errors=True) if p.is_dir() else p.unlink(missing_ok=True)
    return answer.decode().strip() or json.dumps(dict(ok=False, error='the program crashed or used too much time or memory'))


def main(folder):
    """Directly in a folder, without the separation: only for our own programs (tests and known-good answers)."""
    folder, here = Path(folder), os.getcwd()
    language = 'cadquery' if (folder / 'code.py').exists() else 'openscad'
    code = (folder / ('code.py' if language == 'cadquery' else 'code.scad')).read_text('utf8')
    with tempfile.TemporaryDirectory() as d:
        os.chdir(d)
        try:
            save(make(code, language), folder)
        finally:
            os.chdir(here)


if __name__ == '__main__':
    if os.getpid() != 1:
        sys.exit('The builder must be the first process of its own container.')
    import cadquery  # noqa: F401  (loaded early on purpose)
    ctypes.CDLL(None).prctl(4, 0, 0, 0, 0)  # no program can look into this process
    print('ready', flush=True)
    for line in sys.stdin:
        job = json.loads(line)
        print(apart(job['code'], job['language']), flush=True)

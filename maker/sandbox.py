"""Runs on the laptop: starts the containers. The model's code never touches the laptop, the network or the grader.

1. Builder:  runs the programs (maker/build.py). It has no writable folder at all; shapes come back as text.
2. Grader:   never runs a program. It reads the saved shape, measures it and simulates the load (maker/grade.py).
Both stay open, because loading the tools takes much longer than using them.
"""
import json, queue, shutil, subprocess, threading, time, uuid
from pathlib import Path

from maker.build_save import save

HERE = Path(__file__).resolve().parent.parent
IMAGE = 'part-maker-tools'
LOCK = ['--network', 'none', '-e', 'OPENBLAS_NUM_THREADS=1', '-e', 'OMP_NUM_THREADS=1', '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges',
        '--read-only', '--pids-limit', '128', '--tmpfs', '/tmp:size=256m']
QUIET = dict(creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))


def docker(*args, **kw):
    return subprocess.run(['docker', *map(str, args)], capture_output=True, text=True, encoding='utf8', errors='replace', **QUIET, **kw)


def ready():
    """'' when the tools can run, otherwise what is missing."""
    try:
        if docker('info', timeout=40).returncode:
            return 'Docker is not running'
        return '' if docker('image', 'inspect', IMAGE, timeout=40).returncode == 0 else 'the tool container is not built yet'
    except (OSError, subprocess.TimeoutExpired):
        return 'Docker is not running'


class Overloaded(Exception):
    """The laptop was too busy or Docker failed. Says nothing about the program, so it is never counted as its mistake."""


class Open:
    """A container that stays open and answers one line with one line."""

    def __init__(self, module, *options, fresh_after=100):
        self.module, self.options, self.fresh_after, self.p = module, options, fresh_after, None

    def start(self):
        self.name, self.count, self.lines = f'part-maker-{self.module}-{uuid.uuid4().hex[:8]}', 0, queue.Queue()
        self.p = subprocess.Popen(['docker', 'run', '--rm', '-i', '--pull', 'never', '--name', self.name, *LOCK, *self.options,
                                   '-v', f'{HERE / "maker"}:/work/maker:ro', IMAGE, 'python', '-m', f'maker.{self.module}'],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding='utf8', **QUIET)
        threading.Thread(target=self.listen, args=(self.p, self.lines), daemon=True).start()
        if self.answer(400) != 'ready':
            raise Overloaded(f'the {self.module} container did not start')

    @staticmethod
    def listen(p, lines):
        for line in p.stdout:
            lines.put(line.strip())
        lines.put(None)

    def answer(self, seconds):
        try:
            return self.lines.get(timeout=seconds)
        except queue.Empty:
            return None

    def ask(self, line, seconds=900):
        if self.p and self.count >= self.fresh_after:  # a fresh one now and then, so nothing piles up
            self.close()
        if self.p is None:
            self.start()
        self.count += 1
        try:
            self.p.stdin.write(line + '\n')
            self.p.stdin.flush()
        except OSError:
            self.close()
            raise Overloaded(f'the {self.module} container is gone')
        got = self.answer(seconds)
        if got is None:
            self.close()
            raise Overloaded(f'the {self.module} container gave no answer')
        return got

    def close(self):
        if self.p:
            docker('kill', self.name)
            self.p.stdin.close() if self.p.stdin and not self.p.stdin.closed else None
        self.p = None


class Workshop:
    """One builder and one grader. Use one per thread, and close it at the end."""

    def __init__(self, jobs, cpus='1'):
        self.jobs = Path(jobs)
        self.jobs.mkdir(parents=True, exist_ok=True)
        self.builder = Open('build', '--memory', '2g', '--memory-swap', '2g', '--cpus', cpus)
        self.grader = Open('worker', '--memory', '2g', '--cpus', cpus, '-v', f'{self.jobs}:/jobs')

    def make_and_grade(self, folder, code, language, spec):
        folder = Path(folder)
        for wait in (5, 30, None):
            try:
                shutil.rmtree(folder, ignore_errors=True)
                folder.mkdir(parents=True)
                (folder / ('code.py' if language == 'cadquery' else 'code.scad')).write_text(code, 'utf8')
                (folder / 'spec.json').write_text(json.dumps(spec), 'utf8')
                save(json.loads(self.builder.ask(json.dumps(dict(code=code, language=language)))), folder)
                self.grader.ask('/jobs/' + folder.relative_to(self.jobs).as_posix())
                return json.loads((folder / 'report.json').read_text('utf8'))
            except (Overloaded, OSError) as e:
                if wait is None:
                    raise Overloaded(str(e))
                print('trying again:', e, flush=True)
                time.sleep(wait)

    def close(self):
        self.builder.close()
        self.grader.close()

"""Runs on the laptop: starts the containers. The model's code never touches the laptop, the network or the grader.

1. build:  a fresh container per program. No network, read-only, no rights, limited memory, processes and time.
           It can only write the part it made into its own folder.
2. grade:  a second container that has never run the program. It reads the saved shape and measures it.
"""
import json, os, shutil, subprocess, threading, uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
IMAGE = 'part-maker-tools'
LOCK = ['--network', 'none', '-e', 'OPENBLAS_NUM_THREADS=1', '-e', 'OMP_NUM_THREADS=1', '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges', '--read-only', '--pids-limit', '128', '--tmpfs', '/tmp:size=256m']
QUIET = dict(creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))


def docker(*args, **kw):
    return subprocess.run(['docker', *map(str, args)], capture_output=True, text=True, encoding='utf8', errors='replace', **QUIET, **kw)


def ready():
    """'' when the tools can run, otherwise what is missing."""
    try:
        if docker('info', timeout=20).returncode:
            return 'Docker is not running'
        return '' if docker('image', 'inspect', IMAGE, timeout=20).returncode == 0 else 'the tool container is not built yet'
    except (OSError, subprocess.TimeoutExpired):
        return 'Docker is not installed'


def build(folder, code, language, seconds=60):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for f in ('raw.brep', 'raw.stl', 'build.json', 'report.json', 'view.json'):
        (folder / f).unlink(missing_ok=True)
    (folder / ('code.py' if language == 'cadquery' else 'code.scad')).write_text(code, 'utf8')
    name = f'part-maker-build-{uuid.uuid4().hex[:8]}'
    try:
        docker('run', '--rm', '--name', name, *LOCK, '--memory', '1200m', '--memory-swap', '1200m', '--cpus', '1',
               '-v', f'{HERE / "maker"}:/work/maker:ro', '-v', f'{folder}:/job', IMAGE, 'python', '-m', 'maker.build', '/job', timeout=seconds)
    except subprocess.TimeoutExpired:
        docker('kill', name)
        (folder / 'build.json').write_text(json.dumps(dict(ok=False, error=f'the program did not finish in {seconds} seconds')))


class Grader:
    """One grading container kept open. Use one per thread."""

    def __init__(self, jobs, cpus='1.5'):
        self.jobs, self.cpus, self.p, self.count = Path(jobs), cpus, None, 0
        self.jobs.mkdir(parents=True, exist_ok=True)

    def start(self):
        self.name, self.count = f'part-maker-grade-{uuid.uuid4().hex[:8]}', 0
        self.p = subprocess.Popen(['docker', 'run', '--rm', '-i', '--name', self.name, *LOCK, '--memory', '2g', '--cpus', self.cpus,
                                   '-v', f'{HERE / "maker"}:/work/maker:ro', '-v', f'{self.jobs}:/jobs', IMAGE, 'python', '-m', 'maker.worker'],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, **QUIET)
        self.wait('ready')

    def wait(self, word, seconds=300):
        timer = threading.Timer(seconds, lambda: docker('kill', self.name))
        timer.start()
        try:
            for line in self.p.stdout:
                if line.strip() == word:
                    return True
            return False
        finally:
            timer.cancel()

    def grade(self, folder, spec):
        folder = Path(folder)
        (folder / 'spec.json').write_text(json.dumps(spec), 'utf8')
        if self.count >= 60:  # a fresh one now and then, so nothing piles up
            self.close()
        for _ in range(2):
            if self.p is None or self.p.poll() is not None:
                self.start()
            self.count += 1
            try:
                self.p.stdin.write('/jobs/' + folder.relative_to(self.jobs).as_posix() + '\n')
                self.p.stdin.flush()
                if self.wait('done'):
                    return json.loads((folder / 'report.json').read_text('utf8'))
            except OSError:
                pass
            self.p = None
        return dict(passed=False, broken=True, checks=dict(strength=dict(ok=False, problems=['the simulation ran out of time or memory'])))

    def close(self):
        if self.p and self.p.poll() is None:
            self.p.stdin.close()
            try:
                self.p.wait(15)
            except subprocess.TimeoutExpired:
                docker('kill', self.name)
        self.p = None


def make_and_grade(grader, folder, code, language, spec):
    folder = Path(folder)
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    build(folder, code, language)
    return grader.grade(folder, spec)

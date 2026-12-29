"""Opens Part Maker. Nothing to install for the examples; making new parts needs Docker and Ollama.

python start.py          opens the page with the ready-made examples (and makes new parts, if the tools are there)
python start.py --live   gets the tools first: builds the container (about 2.5 GB) and downloads the model (4.7 GB)
python start.py --test   runs all tests
"""
import subprocess, sys, threading, time, urllib.request, webbrowser
from pathlib import Path

HERE = Path(__file__).resolve().parent
URL = 'http://127.0.0.1:8042'
sys.path.insert(0, str(HERE))


def running():
    try:
        return b'Part Maker' in urllib.request.urlopen(URL, timeout=2).read()
    except OSError:
        return False


def get_tools():
    from maker import ask, sandbox
    if sandbox.docker('info').returncode:
        sys.exit('Making new parts needs Docker. Get it at https://www.docker.com, start it and run this again.')
    if sandbox.docker('image', 'inspect', sandbox.IMAGE).returncode:
        print('Building the container with CadQuery, OpenSCAD, Gmsh and CalculiX (only the first time, a few minutes)...')
        subprocess.run(['docker', 'build', '-t', sandbox.IMAGE, '-f', 'docker/Dockerfile', '.'], cwd=HERE, check=True)
    have = ask.models()
    if have is None:
        sys.exit('Making new parts needs Ollama. Get it at https://ollama.com, start it and run this again.')
    if ask.MODEL not in have:
        print(f'Downloading the model {ask.MODEL} (4.7 GB, only the first time)...')
        subprocess.run(['ollama', 'pull', ask.MODEL], check=True)


def test():
    ok = subprocess.run([sys.executable, '-m', 'pytest', '-q', 'tests/test_laptop.py', 'tests/test_escape.py', 'tests/test_page.py'], cwd=HERE).returncode == 0
    from maker import sandbox
    if sandbox.ready():
        sys.exit(f'The slower tests were skipped: {sandbox.ready()}.')
    ok &= subprocess.run(['docker', 'run', '--rm', *sandbox.LOCK, '--memory', '2g', '--cpus', '2', '-v', f'{HERE}:/work:ro', sandbox.IMAGE,
                          'python', '-m', 'pytest', '-q', '-p', 'no:cacheprovider', 'tests/test_tools.py']).returncode == 0
    sys.exit(0 if ok else 1)


def open_page():
    for _ in range(60):
        if running():
            print(f'Ready: {URL}  (press Ctrl+C here to stop)')
            return webbrowser.open(URL)
        time.sleep(.5)


if __name__ == '__main__':
    if sys.version_info < (3, 10):
        sys.exit('This needs Python 3.10 or newer: https://www.python.org/downloads')
    if '--test' in sys.argv:
        test()
    if '--live' in sys.argv:
        get_tools()
    if running():
        print(f'Already running: {URL}')
        webbrowser.open(URL)
        sys.exit()
    threading.Thread(target=open_page, daemon=True).start()
    try:
        subprocess.run([sys.executable, '-X', 'utf8', HERE / 'app.py'], cwd=HERE)
    except KeyboardInterrupt:
        pass

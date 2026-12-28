"""Keeps the graphics card for one turn and runs the commands that appear in work/todo.txt, until 'end', 8 idle minutes, or 75 minutes."""
import subprocess, sys, time
sys.path.insert(0, ".")
from pathlib import Path
todo, t0, idle, done = Path('work/todo.txt'), time.time(), time.time(), 0
while time.time() - t0 < 75 * 60 and time.time() - idle < 8 * 60:
    lines = todo.read_text().splitlines() if todo.exists() else []
    if len(lines) > done:
        c = lines[done]; done += 1
        if c == 'end': break
        print('##', c, flush=True); subprocess.run([sys.executable, '-u', '-X', 'utf8', '-m', *c.split()]); print('## finished', c, flush=True); idle = time.time()
    time.sleep(2)
from maker import ask
ask.unload()

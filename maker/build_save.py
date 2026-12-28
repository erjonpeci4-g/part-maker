"""Writes what the builder sent back into a folder. Apart from build.py, because the laptop needs it without the Linux parts."""
import base64, json
from pathlib import Path


def save(answer, folder):
    """Writes the shape and build.json into a folder, for the grader."""
    if answer.get('ok'):
        data = base64.b64decode(answer.pop('data'))
        (Path(folder) / answer['file']).write_bytes(data)
    (Path(folder) / 'build.json').write_text(json.dumps(answer))

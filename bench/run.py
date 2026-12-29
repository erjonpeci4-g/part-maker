"""Runs the model on the requests and saves every try. Stop it and start it again at any time: it goes on where it was.

python C:/Users/erjon/Projects/gpu.py part-maker python -m bench.run practice --seeds 2
python C:/Users/erjon/Projects/gpu.py part-maker python -m bench.run sealed --seeds 3
Every try lands in results/<set>/<language>/<request>/<seed>/<mode>-<number>.json with the program and the full report.
"""
import argparse, json, queue, threading, time
from pathlib import Path

from maker import ask  # noqa
from maker.families import FAMILIES, make
from maker.loop import TRIES, content, one_try
from maker.sandbox import Workshop

HERE = Path(__file__).resolve().parent.parent


def requests(which=None):
    rows = json.loads((HERE / 'data/requests.json').read_text('utf8'))
    return {r['id']: make(r['family'], r['params']) for r in rows if which in (None, FAMILIES[r['family']]['split'])}


def main():
    a = argparse.ArgumentParser()
    a.add_argument('set', choices=['practice', 'sealed'])
    a.add_argument('--seeds', type=int, default=2)
    a.add_argument('--languages', default='cadquery,openscad')
    a.add_argument('--modes', default='loop,again,shape')
    a.add_argument('--out', default='results')
    a.add_argument('--minutes', type=float, default=80)
    a.add_argument('--only', help='names of requests, with commas')
    a.add_argument('--threads', type=int, default=2)
    a = a.parse_args()
    end, todo, stats = time.time() + a.minutes * 60, queue.Queue(), []
    for seed in range(1, a.seeds + 1):
        for language in a.languages.split(','):
            for name, spec in requests(a.set).items():
                if not a.only or name in a.only.split(','):
                    todo.put((language, name, seed, spec))

    def work(k):
        shop = Workshop(HERE / 'work/jobs')
        while time.time() < end:
            try:
                language, name, seed, spec = todo.get_nowait()
            except queue.Empty:
                break
            place = HERE / a.out / a.set / language / name / str(seed)
            place.mkdir(parents=True, exist_ok=True)

            def attempt(mode, number, before):
                label = 'first' if number == 0 else f'{mode}-{number}'
                saved = place / f'{label}.json'
                if saved.exists():
                    return json.loads(saved.read_text('utf8'))
                t = time.time()
                r = one_try(spec, language, seed, number, mode, before, shop, HERE / 'work/jobs' / a.out / a.set / language / name / str(seed) / label)
                r['seconds'] = round(time.time() - t, 1)
                if r['report'].get('broken'):
                    print('GRADER BROKEN', saved, r['report'], flush=True)
                saved.write_text(json.dumps(r, indent=1), 'utf8')
                bad = [k for k, c in r['report']['checks'].items() if not c['ok']]
                print(f'{time.strftime("%H:%M:%S")} {language} {name} {seed} {label}: {"PASS" if r["report"]["passed"] else ", ".join(bad)} ({r["seconds"]} s)', flush=True)
                return r

            first = attempt('', 0, None)
            for mode in a.modes.split(','):
                last = first
                for number in range(1, TRIES):
                    if content(last['report'], mode) or time.time() > end + 300:
                        break
                    last = attempt(mode, number, last['next'])
        shop.close()

    threads = [threading.Thread(target=work, args=(k,)) for k in range(a.threads)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    ask.unload()
    print('left:', todo.qsize())


if __name__ == '__main__':
    main()

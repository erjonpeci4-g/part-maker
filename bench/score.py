"""Turns the saved tries into the numbers in the README.  python -m bench.score practice|sealed [--out results]

A request counts as met only if every check passes. Ranges are 95% intervals from redrawing whole requests
(not single tries, because tries of one request are alike).
"""
import collections, json, random, sys
from pathlib import Path

from bench.run import HERE, requests
from maker.loop import TRIES, content

MODES = ('loop', 'again', 'shape')


def chains(which, out='results'):
    """{(language, mode): {request: [per seed: list of reports, first try first]}}"""
    found = collections.defaultdict(lambda: collections.defaultdict(list))
    for language in ('cadquery', 'openscad'):
        for name in requests(which):
            for place in sorted((HERE / out / which / language / name).glob('*')):
                if not (place / 'first.json').exists():
                    continue
                first = json.loads((place / 'first.json').read_text('utf8'))['report']
                for mode in MODES:
                    chain = [first]
                    while len(chain) < TRIES and not content(chain[-1], mode):
                        f = place / f'{mode}-{len(chain)}.json'
                        if not f.exists():
                            break
                        chain.append(json.loads(f.read_text('utf8'))['report'])
                    # A run that stopped at a false pass (see bench/regrade.py) used fewer tries, and is a miss.
                    if len(chain) == TRIES or content(chain[-1], mode) or any(r.get('regraded') for r in chain) and mode in modes_run(place):
                        found[language, mode][name].append(chain)
    return found


def modes_run(place):
    """Which ways of working were used here, also when the first try already ended it."""
    return [m for m in MODES if m == 'loop' or (place / f'{m}-1.json').exists()]


def met(chain, mode, tries=TRIES):
    chain = chain[:tries]
    return chain[-1]['passed'] if mode == 'shape' else any(r['passed'] for r in chain)


def share(per_request):
    values = [v for vs in per_request.values() for v in vs]
    return sum(values) / len(values)


def interval(per_request, other=None, n=4000):
    """95% range of the share, or of the difference to `other` when given (same requests drawn for both)."""
    rnd, names, got = random.Random(1), sorted(per_request), []
    for _ in range(n):
        pick = [rnd.choice(names) for _ in names]
        one = lambda d: sum(sum(d[k]) for k in pick) / sum(len(d[k]) for k in pick)
        got.append(one(per_request) - (one(other) if other else 0))
    got.sort()
    return got[int(.025 * n)], got[int(.975 * n)]


def main(which, out='results'):
    found, summary = chains(which, out), {}
    for language in ('cadquery', 'openscad'):
        if not found[language, 'loop']:
            continue
        row = {}
        table = {'first': {k: [c[0]['passed'] for c in v] for k, v in found[language, 'loop'].items()}}
        for mode in MODES:
            table[mode] = {k: [met(c, mode) for c in v] for k, v in found[language, mode].items()}
        for k, t in table.items():
            if t:
                lo, hi = interval(t)
                row[k] = dict(met=sum(map(sum, t.values())), of=sum(map(len, t.values())), share=round(share(t), 3), low=round(lo, 3), high=round(hi, 3),
                              requests_ever=sum(any(v) for v in t.values()))
        for a, b in (('loop', 'first'), ('loop', 'again'), ('loop', 'shape')):
            if table.get(a) and table.get(b) and table[a].keys() == table[b].keys():
                lo, hi = interval(table[a], table[b])
                row[f'{a} minus {b}'] = dict(points=round(share(table[a]) - share(table[b]), 3), low=round(lo, 3), high=round(hi, 3))
        row['after each try'] = {m: [round(share({k: [met(c, m, n) for c in v] for k, v in found[language, m].items()}), 3) for n in range(1, TRIES + 1)]
                                 for m in ('loop', 'again') if found[language, m]}
        fails = collections.Counter()
        for v in found[language, 'loop'].values():
            for c in v:
                fails.update('first: ' + k for k, x in c[0]['checks'].items() if not x['ok'])
                if not c[-1]['passed']:
                    fails.update('end: ' + k for k, x in c[-1]['checks'].items() if not x['ok'])
        row['failed checks'] = dict(fails.most_common())
        row['shape right on the first try'] = round(sum(content(c[0], 'shape') or all(c[0]['checks'].get(k, {}).get('ok') for k in ('size', 'holes', 'shape'))
                                                        for v in found[language, 'loop'].values() for c in v) / row['first']['of'], 3)
        row['per request'] = {k: dict(first=sum(table['first'][k]), loop=sum(table['loop'].get(k, [])), again=sum(table['again'].get(k, [])), of=len(v)) for k, v in table['first'].items()}
        summary[language] = row
    (HERE / out / f'{which}-scores.json').write_text(json.dumps(summary, indent=1))
    for language, row in summary.items():
        print('\n' + language)
        for k, v in row.items():
            print(' ', k, v)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[3] if len(sys.argv) > 3 else 'results')

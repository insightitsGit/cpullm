"""Semantic reframing of open problems, one at a time: term relations from ingest, then deduction, checks,
abduction and induction.

No model is involved. The relations come from the base table (tools/build_term_relations.py) and any corpus
tables given; the computations come from the Math node; the bridge identities are checked by Derive.

usage: python tools/research/semantic/run.py OUT.json [CORPUS_TABLE.json ...] [--only NAME[,NAME...]]

With corpus tables (tools/build_math_corpus_relations.py) the base table is combined with them.
"""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'src'))

PROBLEMS = {'erdos_straus': 'Prove the Erdős–Straus conjecture', 'collatz': 'Prove the Collatz conjecture',
            'goldbach': 'Prove the Goldbach conjecture', 'riemann': 'Prove the Riemann hypothesis'}


def evidence(name: str) -> dict:
    """The observations each problem's abduction is tested on, and the series its induction fits."""
    from cpu_llm.math_probe import probe
    from cpu_llm import semantic_reframe as s
    if name == 'erdos_straus':
        counts = s.es_counts(primes_per_window=30, windows=12, start=100, stop=30_000)
        xs, ys = [r['p'] for r in counts['rows']], [r['average'] for r in counts['rows']]
        return dict(observed={counts['observation']: dict(es_log_exponent=counts['exponent'])}, data=counts,
                    induction=[dict(series='average number of solutions f(p) over 30 primes near p, 100 <= p <= 30000',
                                    x=xs, y=ys, fits=s.induce(xs, ys, laws=('log2', 'log3', 'power')))])
    if name == 'collatz':
        drift = s.collatz_drift()
        slope = s.collatz_stopping_slope()
        remaining = [probe(dict(name='collatz_descent', power=k), seconds=30)['remaining'] for k in range(2, 21)]
        xs, ys = [r['n'] for r in slope['rows']], [r['max_steps'] for r in slope['rows']]
        return dict(observed={drift['observation']: dict(collatz_drift=drift['value']),
                              slope['observation']: dict(collatz_stopping_slope=slope['slope'])},
                    data=dict(drift=drift, stopping=slope),
                    induction=[dict(series='classes mod 2**k that do not descend, k = 2..20', x=list(range(2, 21)),
                                    y=remaining, fits=s.induce(list(range(2, 21)), remaining,
                                                               laws=('geometric', 'power'))),
                               dict(series='largest total stopping time in [N, 2N)', x=xs, y=ys,
                                    fits=s.induce(xs, ys, laws=('log2', 'power', 'log3')))])
    if name == 'goldbach':
        counts = s.goldbach_counts()
        edge = s.goldbach_lower_edge()
        tail = counts['rows'][len(counts['rows']) // 2:]
        xs = [r['n'] for r in counts['rows']]
        ex, ey = [r['n'] for r in edge['rows']], [r['smallest'] for r in edge['rows']]
        return dict(observed={counts['observation']: dict(
                        goldbach_ratio=round(sum(r['ratio'] for r in tail) / len(tail), 4)),
                        edge['observation']: {}},
                    data=dict(counts=counts, lower_edge=edge),
                    induction=[dict(series='r(2n) divided by its singular factor, 40 points up to n = 100000', x=xs,
                                    y=[r['count'] / r['singular_factor'] for r in counts['rows']],
                                    fits=s.induce(xs, [r['count'] / r['singular_factor'] for r in counts['rows']],
                                                  laws=('power', 'n_over_log2'))),
                               dict(series='smallest r(2n) in 40 windows up to n = 500000 (lower edge of the comet)',
                                    x=ex, y=ey, fits=s.induce(ex, ey, laws=('power', 'n_over_log2')))])
    if name == 'riemann':
        windows = [(10.0, 3_000.0), (10_000.0, 13_000.0), (100_000.0, 102_000.0), (1_000_000.0, 1_001_000.0)]
        spacing = [s.zero_spacings(lo, hi) for lo, hi in windows]
        error = s.prime_count_error()
        return dict(observed={spacing[-1]['observation']: dict(zeta_spacing_variance=spacing[-1]['value'])},
                    data=dict(zero_spacings=spacing),
                    induction=[dict(series='max |pi(y) - li(y)| for y <= x, at 40 points up to x = 10^7',
                                    x=error['x'], y=error['y'],
                                    fits=s.induce(error['x'], error['y'], laws=('power', 'sqrt_log', 'sqrt_over_log')))])
    raise KeyError(name)


def main():
    from cpu_llm.semantic_reframe import combined_table, reframe
    args = [a for a in sys.argv[2:] if not a.startswith('--only')]
    only = next((a.split('=', 1)[1] for a in sys.argv[2:] if a.startswith('--only=')), None)
    names = only.split(',') if only else list(PROBLEMS)
    table = combined_table(*args)
    out = {}
    for name in names:
        started = time.time()
        found = evidence(name)
        receipt = reframe(PROBLEMS[name], table=table, observations=found['observed'])
        receipt['induction'] = found['induction']
        receipt['observations'] = found['data']
        receipt.pop('rules', None)
        receipt['seconds'] = round(time.time() - started, 1)
        out[name] = receipt
        print(f"\n== {receipt['term']}: {len(receipt['frames'])} frames, closure {receipt['closure']}, "
              f"{receipt['seconds']} s")
        for f in receipt['frames']:
            check = f.get('check') or {}
            print(f"  [{f['kind']}] {f['status']}, {check.get('status')}: {f['frame'][:150]}")
        for a in receipt['abduction']:
            print(f"  abduction: {a['observation']} -> {a['hypothesis']} {a.get('test')}")
        for series in found['induction']:
            print(f"  induction: {series['series']}")
            for fit in series['fits']:
                print(f"    {fit['law']} b={fit['b']} held-out error {fit['held_out_error']}")
        for p in receipt['proposals']:
            test = p.get('test') or {}
            print(f"  proposal [{p['kind']}, {p['field']}, {p.get('check')}, test {test.get('name')}: {test.get('status')}]: "
                  f"{(p.get('anchor') or p.get('word'))[:60]} <-> {p['field_relation'][:110]} {p.get('shared') or ''}")
        print('  strongest:', receipt['strongest'][:10])
        print('  related results:', [r['frame'] for r in receipt['related_results']][:10])
    out['table'] = dict(rows=len(table.rows), sources=[Path(a).name + ' (rebuilt locally, not committed)'
                                                       for a in args])
    json.dump(out, open(sys.argv[1], 'w'), indent=1, default=str)


if __name__ == '__main__':
    main()

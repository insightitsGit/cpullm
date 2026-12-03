"""Semantic reframing of Collatz and Goldbach: term relations from ingest, then deduction, abduction, induction.

No model is involved. The relations come from the base table (tools/build_term_relations.py); the computations
come from the Math node; the bridge identities are checked by Derive.

usage: python tools/research/semantic/run.py OUT.json [CORPUS_TABLE.json ...]

With corpus tables (tools/build_math_corpus_relations.py) the base table is combined with them.
"""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'src'))

PROBLEMS = {'collatz': 'Prove the Collatz conjecture', 'goldbach': 'Prove the Goldbach conjecture',
            'riemann': 'Prove the Riemann hypothesis'}


def main():
    from cpu_llm.math_probe import probe
    from cpu_llm.semantic_reframe import (collatz_drift, combined_table, goldbach_counts, induce, prime_count_error,
                                          reframe, zero_spacings)
    table = combined_table(*sys.argv[2:])
    started = time.time()
    drift = collatz_drift()
    counts = goldbach_counts()
    tail = counts['rows'][len(counts['rows']) // 2:]
    windows = [(10.0, 3_000.0), (10_000.0, 13_000.0), (100_000.0, 102_000.0), (1_000_000.0, 1_001_000.0)]
    spacing = [zero_spacings(lo, hi) for lo, hi in windows]
    error = prime_count_error()
    observations = {
        'collatz': {drift['observation']: dict(collatz_drift=drift['value'])},
        'goldbach': {counts['observation']: dict(goldbach_ratio=round(sum(r['ratio'] for r in tail) / len(tail), 4))},
        'riemann': {spacing[-1]['observation']: dict(zeta_spacing_variance=spacing[-1]['value'])},
    }
    remaining = [probe(dict(name='collatz_descent', power=k), seconds=30)['remaining'] for k in range(2, 21)]
    induction = {
        'collatz': dict(series='classes mod 2**k that do not descend, k = 2..20', x=list(range(2, 21)), y=remaining,
                        fits=induce(list(range(2, 21)), remaining, laws=('geometric', 'power'))),
        'goldbach': dict(series='r(2n) divided by its singular factor (from the abduced Hardy-Littlewood '
                                'hypothesis), at 40 points up to n = 100000',
                         x=[r['n'] for r in counts['rows']], y=[r['count'] / r['singular_factor'] for r in counts['rows']],
                         raw_fits=induce([r['n'] for r in counts['rows']], [r['count'] for r in counts['rows']],
                                         laws=('power', 'n_over_log2')),
                         fits=induce([r['n'] for r in counts['rows']],
                                     [r['count'] / r['singular_factor'] for r in counts['rows']],
                                     laws=('power', 'n_over_log2'))),
        'riemann': dict(series='max |pi(y) - li(y)| for y <= x, at 40 points up to x = 10^7',
                        x=error['x'], y=error['y'],
                        fits=induce(error['x'], error['y'], laws=('power', 'sqrt_log', 'sqrt_over_log'))),
    }
    out = {}
    for name, problem in PROBLEMS.items():
        receipt = reframe(problem, table=table, observations=observations[name])
        receipt['induction'] = induction[name]
        receipt['observations'] = dict(collatz=drift, goldbach=counts, riemann=dict(zero_spacings=spacing))[name]
        out[name] = receipt
        print(f"\n== {receipt['term']}: {len(receipt['frames'])} frames, closure {receipt['closure']}")
        for f in receipt['frames']:
            check = f.get('check') or {}
            print(f"  [{f['kind']}] {f['status']}, depth {f['depth']}, association {f['association']}, "
                  f"{check.get('status')}: {f['frame']}")
        for a in receipt['abduction']:
            print(f"  abduction: {a['observation']} -> {a['hypothesis']} {a.get('test')}")
        for label in ('raw_fits', 'fits'):
            for fit in induction[name].get(label, []):
                print(f"  induction ({label}): {fit['law']} b={fit['b']} held-out error {fit['held_out_error']}")
    for receipt in out.values():
        receipt.pop('rules', None)
    out['table'] = dict(rows=len(table.rows), sources=sys.argv[2:])
    out['seconds'] = round(time.time() - started, 1)
    json.dump(out, open(sys.argv[1], 'w'), indent=1, default=str)
    print('seconds', out['seconds'])


if __name__ == '__main__':
    main()

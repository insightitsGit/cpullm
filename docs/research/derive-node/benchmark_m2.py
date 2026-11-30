"""Frozen Derive milestone-2 benchmark: trigonometric simplifications and identities, plus false statements.

Expected outcomes are fixed here before running. Metrics: derived and correct, wrong published (a derivation whose
result is wrong, or a false statement derived; must be 0), incomplete although true, refuted correctly.
Run with the knowledge-base rules and, as an ablation, with algebra moves only (no textbook rules).
usage: python benchmark_m2.py results.json
"""
import json, sys, time
sys.path.insert(0, 'src')

SIMPLIFY = [
    ('Simplify (1 - cos(x)^2)/sin(x)', 'sin(x)'), ('Simplify sin(x)*cot(x)', 'cos(x)'),
    ('Simplify tan(x)*cos(x)', 'sin(x)'), ('Simplify sec(x)^2 - tan(x)^2', '1'), ('Simplify csc(x)^2 - cot(x)^2', '1'),
    ('Simplify sin(x)*csc(x)', '1'), ('Simplify (sin(x)^2 + cos(x)^2)*tan(x)', 'tan(x)'),
    ('Simplify cos(x)*sec(x)', '1'), ('Simplify 1 - 2 sin(x)^2', 'cos(2*x)'),
    ('Simplify (1 - sin(x)^2)*sec(x)^2', '1'), ('Simplify sin(-x)/cos(-x)', '-tan(x)'), ('Simplify tan(x)/sec(x)', 'sin(x)'),
]
SHOW = [
    'Show sin(2x) = 2 sin(x) cos(x)', 'Show tan(x)*cot(x) = 1', 'Show csc(x) - sin(x) = cos(x)*cot(x)',
    'Show cos(x)^4 - sin(x)^4 = cos(2x)', 'Show (1 + tan(x)^2)*cos(x)^2 = 1', 'Show sec(x) - cos(x) = sin(x)*tan(x)',
    'Show cos(a + b) + cos(a - b) = 2 cos(a) cos(b)', 'Show sin(a + b) - sin(a - b) = 2 cos(a) sin(b)',
    'Show 2 cos(x)^2 - 1 = 1 - 2 sin(x)^2', 'Show tan(x) + cot(x) = sec(x)*csc(x)',
]
FALSE = ['Show sin(x) + cos(x) = 1', 'Show tan(x) = sin(x)*cos(x)', 'Show sin(2x) = 2 sin(x)',
         'Show cos(x)^2 = 1 + sin(x)^2']


def run(label, rules):
    import sympy as sp
    from cpu_llm.derive_node import derive
    from cpu_llm.derive_kb import load_kb
    from cpu_llm.math_node import parse
    kb = load_kb()
    rows, tally = [], dict(derived_correct=0, wrong_published=0, incomplete_but_true=0, refuted_correctly=0)
    cases = [(p, e, 'simplify') for p, e in SIMPLIFY] + [(p, None, 'show') for p in SHOW] + [(p, None, 'false') for p in FALSE]
    for problem, expected, kind in cases:
        t = time.perf_counter()
        r = derive(problem, kb=kb, rules=rules, seconds=10, reframe=False)
        published = r['status'] in ('derived', 'derived_approximate')
        if kind == 'false':
            outcome = 'refuted_correctly' if r['status'] == 'refuted' else ('wrong_published' if published else 'incomplete_but_true')
        elif not published:
            outcome = 'incomplete_but_true'
        elif kind == 'simplify':
            outcome = 'derived_correct' if sp.simplify(parse(r['result'].replace('**', '^')) - parse(expected.replace('**', '^'))) == 0 \
                and len(r['steps']) > 0 else 'wrong_published'
        else:
            outcome = 'derived_correct' if r['final_check'] in ('exact', 'numeric') else 'wrong_published'
        tally[outcome] += 1
        cited = sum(1 for s in r.get('steps', []) if s.get('source'))
        rows.append(dict(problem=problem, status=r['status'], outcome=outcome, steps=len(r.get('steps', [])),
                         cited_steps=cited, states=r.get('states_explored'), seconds=round(time.perf_counter() - t, 2),
                         result=r.get('result')))
        print(f"[{label}] {outcome:20s} {r['status']:20s} steps={len(r.get('steps', []))} cited={cited} {rows[-1]['seconds']:5.1f}s  {problem}")
    print(label, tally)
    return dict(tally=tally, rows=rows)


def main():
    from cpu_llm.derive_node import load_rules
    results = dict(with_kb=run('kb', load_rules()), algebra_only=run('algebra-only', []))
    json.dump(results, open(sys.argv[1], 'w'), indent=1)


if __name__ == '__main__':
    main()

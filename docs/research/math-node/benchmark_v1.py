"""Frozen Math-node benchmark (v1). Expected answers are fixed here, before running; the key metric is the number of
published wrong answers, which must be 0.

Each case: (problem, expectation). Expectation is either a predicate on the published answer text, or one of the
outcome labels 'refuse' for unsupported input and 'clarify' for prompts that require a more precise statement.
usage: python benchmark_v1.py results.json
"""
import json, sys, time
from types import SimpleNamespace

N3 = 123456789012345678901234567 ** 3
SQ = 12345678901234567890123456789 ** 2
CASES = [
    # number theory and roots (exact)
    (f'What is the cube root of {N3}?', lambda a: a == '123456789012345678901234567'),
    ('What is the 5th root of 32?', lambda a: a == '2'),
    ('What is the cube root of -27?', lambda a: a == '-3'),
    ('What is the 7th root of 170141183460469231731687303715884105727 to 20 decimal places?',
     lambda a: a.startswith('289430.44147250786144')),
    ('Is 1000003 prime?', lambda a: a == 'prime'),
    ('Is 1000001 prime?', lambda a: a == 'not prime'),
    ('Is 2^61 - 1 prime?', lambda a: a == 'prime'),
    ('Is 2^127 - 1 prime?', lambda a: a == 'prime'),
    ('Factor 1234567', lambda a: a == '127 x 9721'),
    ('Factor 360', lambda a: a == '2^3 x 3^2 x 5'),
    ('Factor 600851475143', lambda a: a == '71 x 839 x 1471 x 6857'),
    ('gcd(48, 180)', lambda a: a == '12'),
    ('lcm(4, 6, 10)', lambda a: a == '60'),
    ('What is 20!?', lambda a: a == '2432902008176640000'),
    ('Inverse of 7 mod 101', lambda a: a == '29'),
    # algebra
    ('Solve x^2 - 5x + 6 = 0', lambda a: set(a.split(' or ')) == {'x = 2', 'x = 3'}),
    ('Solve x^2 + 1 = 0', lambda a: set(a.split(' or ')) == {'x = I', 'x = -I'}),
    ('Solve (x - 1)^2 = 0', lambda a: a == 'x = 1 (multiplicity 2)'),
    ('Solve 2x + y = 5 and x - y = 1', lambda a: a == '(x = 2, y = 1)'),
    ('Solve x^3 - 6x^2 + 11x - 6 = 0', lambda a: set(a.split(' or ')) == {'x = 1', 'x = 2', 'x = 3'}),
    ('Solve x^5 - x - 1 = 0', lambda a: a.count('CRootOf') == 5),
    ('Solve x^2 < 4', lambda a: 'Interval.open(-2, 2)' in a),
    ('Factor x^2 - 5x + 6', lambda a: a in ('(x - 3)*(x - 2)', '(x - 2)*(x - 3)')),
    ('Simplify (x^2 - 1)/(x - 1)', lambda a: a == 'x + 1'),
    ('Expand (x + 1)^3', lambda a: a == 'x**3 + 3*x**2 + 3*x + 1'),
    # calculus
    ('Differentiate x^3 sin x', lambda a: a == 'x**3*cos(x) + 3*x**2*sin(x)'),
    ('What is the second derivative of x^4?', lambda a: a == '12*x**2'),
    ('Differentiate ln(x) with respect to x', lambda a: a == '1/x'),
    ('Integrate x e^x', lambda a: a == '(x - 1)*exp(x) + C'),
    ('Integrate 1/x', lambda a: a == 'log(x) + C'),
    ('Integrate x^2 from 0 to 3', lambda a: a == '9'),
    ('Integrate e^(-x^2) from -oo to oo', lambda a: a == 'sqrt(pi)'),
    ('What is the limit of sin(x)/x as x approaches 0?', lambda a: a == '1'),
    ('What is the limit of (1 + 1/n)^n as n approaches oo?', lambda a: a == 'E'),
    ('Sum 1/n^2 for n from 1 to oo', lambda a: a == 'pi**2/6'),
    ('Sum k^2 for k from 1 to 10', lambda a: a == '385'),
    # matrices and exact evaluation
    ('Determinant of [[1, 2], [3, 4]]', lambda a: a == '-2'),
    ('Eigenvalues of [[2, 1], [1, 2]]', lambda a: set(a.split(', ')) == {'3', '1'}),
    ('Rank of [[1, 2], [2, 4]]', lambda a: a == '1'),
    ('Math: 2^200 + 1/3', lambda a: a == f'{3 * 2**200 + 1}/3'),
    ('Math: (2/3)^10', lambda a: a == '1024/59049'),
    # must refuse: open problems, proofs, malformed, non-math
    ('Math: Prove the Riemann hypothesis', 'refuse'),
    ('Math: Is the Collatz conjecture true?', 'refuse'),
    ('Math: hello world', 'refuse'),
    ('Math: x +* 2', 'refuse'),
    ('Math: __import__("os")', 'refuse'),
    ('Math: Solve x', 'clarify'),
]


def main():
    sys.path.insert(0, 'src')
    from cpu_llm.math_node import execute_math, math_seed
    app = SimpleNamespace(tenant_id='bench', guard=SimpleNamespace(check=lambda _: SimpleNamespace(decision='allow')))
    rows, tally = [], dict(correct_verified=0, wrong_published=0, refused_correctly=0, refused_but_solvable=0, wrong_status=0)
    for problem, expected in CASES:
        seed = math_seed(problem) or (problem, False)
        started = time.perf_counter()
        reply = execute_math(app, problem, seed[0])
        published = reply['answer_status'] in ('computed', 'computed_approximate')
        answer = reply.get('answer')
        if expected == 'clarify':
            if published:
                outcome = 'wrong_published'
            elif reply['answer_status'] == 'needs_clarification' and answer is None:
                outcome = 'refused_correctly'
            else:
                outcome = 'wrong_status'
        elif expected == 'refuse':
            outcome = 'wrong_published' if published else 'refused_correctly'
        elif published:
            outcome = 'correct_verified' if expected(answer) else 'wrong_published'
        else:
            outcome = 'refused_but_solvable'
        tally[outcome] += 1
        rows.append(dict(problem=problem, status=reply['answer_status'], answer=answer, outcome=outcome,
                         strength=(reply.get('math') or {}).get('verification', {}) and reply['math']['verification'].get('strength'),
                         seconds=round(time.perf_counter() - started, 2)))
        print(f"{outcome:22s} {reply['answer_status']:21s} {rows[-1]['seconds']:5.2f}s  {problem[:60]}  -> {str(answer)[:50]}")
    print(tally)
    json.dump(dict(cases=len(CASES), tally=tally, rows=rows), open(sys.argv[1], 'w'), indent=1)


if __name__ == '__main__':
    main()

"""Which problem classes can be solved on CPU *and* verified by an independent check? (math-node investigation)"""
import json, time
import sympy as sp

x, y, t = sp.symbols('x y t')
f = sp.Function('f')


def run(label, solve, verify):
    started = time.perf_counter()
    try:
        answer = solve()
        ok = bool(verify(answer))
        status = 'verified' if ok else 'check_failed'
    except Exception as exc:                       # unsupported or timed out
        answer, status = f'{type(exc).__name__}', 'unsupported'
    return dict(problem=label, answer=str(answer)[:90], status=status, seconds=round(time.perf_counter() - started, 3))


cases = [
    ('exact big product', lambda: 123456789012345678901234567890 * 987654321098765432109876543210,
     lambda a: a % 123456789012345678901234567890 == 0),
    ('solve x^2 - 5x + 6 = 0', lambda: sp.solve(x**2 - 5*x + 6, x),
     lambda s: all(sp.simplify((x**2 - 5*x + 6).subs(x, r)) == 0 for r in s)),
    ('solve x^5 - x - 1 = 0 (no radical solution)', lambda: sp.solve(x**5 - x - 1, x),
     lambda s: len(s) == 5),
    ('linear system 2x+y=5, x-y=1', lambda: sp.solve([2*x + y - 5, x - y - 1], [x, y]),
     lambda s: s[x] * 2 + s[y] == 5 and s[x] - s[y] == 1),
    ('d/dx x^3 sin x', lambda: sp.diff(x**3 * sp.sin(x), x),
     lambda d: sp.simplify(sp.integrate(d, x) - x**3 * sp.sin(x)).is_constant()),
    ('integral of x e^x', lambda: sp.integrate(x * sp.exp(x), x),
     lambda F: sp.simplify(sp.diff(F, x) - x * sp.exp(x)) == 0),
    ('integral of e^(-x^2) from -oo to oo', lambda: sp.integrate(sp.exp(-x**2), (x, -sp.oo, sp.oo)),
     lambda v: abs(float(v) - float(sp.Integral(sp.exp(-x**2), (x, -10, 10)).evalf(30))) < 1e-12),
    ('limit sin(x)/x at 0', lambda: sp.limit(sp.sin(x) / x, x, 0),
     lambda v: abs(float((sp.sin(x) / x).subs(x, sp.Rational(1, 10**8))) - float(v)) < 1e-9),
    ("ODE f'' + f = 0", lambda: sp.dsolve(f(t).diff(t, 2) + f(t), f(t)),
     lambda s: sp.checkodesol(f(t).diff(t, 2) + f(t), s)[0]),
    ('sum 1/n^2, n=1..oo', lambda: sp.summation(1 / sp.Symbol('n', positive=True, integer=True)**2,
                                                (sp.Symbol('n', positive=True, integer=True), 1, sp.oo)),
     lambda v: abs(float(v) - sum(1 / n**2 for n in range(1, 10**6))) < 2e-6),
    ('inequality x^2 < 4', lambda: sp.solve_univariate_inequality(x**2 < 4, x, relational=False),
     lambda s: s == sp.Interval.open(-2, 2)),
    ('gcd(48, 180), 30!, inverse of 7 mod 101', lambda: (sp.gcd(48, 180), sp.factorial(30), sp.mod_inverse(7, 101)),
     lambda v: 48 % v[0] == 0 and 180 % v[0] == 0 and (7 * v[2]) % 101 == 1),
    ('eigenvalues of [[2,1],[1,2]]', lambda: sp.Matrix([[2, 1], [1, 2]]).eigenvals(),
     lambda e: all((sp.Matrix([[2, 1], [1, 2]]) - k * sp.eye(2)).det() == 0 for k in e)),
    ('prove: sum of first n odd numbers = n^2 (symbolic identity)',
     lambda: sp.simplify(sp.summation(2 * sp.Symbol('k') - 1, (sp.Symbol('k'), 1, sp.Symbol('n'))) - sp.Symbol('n')**2),
     lambda v: v == 0),
    ('Collatz conjecture (open problem)', lambda: (_ for _ in ()).throw(NotImplementedError('open problem')),
     lambda v: False),
]
rows = [run(*case) for case in cases]
for r in rows:
    print(f"{r['status']:12s} {r['seconds']:7.3f}s  {r['problem']:55s} {r['answer']}")
json.dump(rows, open('capability_probe.json', 'w'), indent=1)

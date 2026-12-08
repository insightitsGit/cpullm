# Usage: python tools/research/erdos_straus/search_families.py OUT.json
"""Faster proposer search: integer screening at sample points, sympy only to confirm the winners."""
import json, math, sys
import sympy as sp
k = sp.Symbol('k')
PTS = range(0, 7)

def ok_int(fn):
    try:
        vals = [fn(v) for v in PTS]
    except ZeroDivisionError:
        return False
    return all(v.denominator == 1 and v > 0 for v in vals)

def confirm(M, r, a, uexpr):
    n = M * k + r; x = (n + a) / 4; N = sp.expand(n * x); u = uexpr(n, x)
    y = sp.cancel((N + u) / a); z = sp.cancel(N * (N + u) / (a * u))
    out = []
    for e in (x, y, z):
        num, den = sp.fraction(sp.cancel(e))
        if not den.is_Integer: return None
        p = sp.Poly(sp.expand(num), k)
        if any((c / den).q != 1 for c in p.coeffs()): return None
        out.append(sp.factor(sp.expand(e)))
    assert sp.simplify(4 / n - sum(1 / e for e in out)) == 0
    return [str(e) for e in out]

from fractions import Fraction as F
FACTORS = [('1', lambda n, x: 1), ('n', lambda n, x: n), ('x', lambda n, x: x), ('n*x', lambda n, x: n * x),
           ('n**2', lambda n, x: n * n), ('x**2', lambda n, x: x * x)]
CONST = (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 14, 15, 16, 18, 20, 21, 24, 28, 30, 35, 40, 42, 48, 56, 60)

def family(M, r, amax=80):
    for a in range(1, amax):
        if (r + a) % 4: continue
        for fname, f in FACTORS:
            for c in CONST:
                def y_of(kv, c=c, f=f, a=a):
                    n = F(M * kv + r); x = (n + a) / 4; N = n * x; u = c * f(n, x)
                    return (N + u) / a
                def z_of(kv, c=c, f=f, a=a):
                    n = F(M * kv + r); x = (n + a) / 4; N = n * x; u = c * f(n, x)
                    return N * (N + u) / (a * u)
                def x_of(kv, a=a):
                    return (F(M * kv + r) + a) / 4
                if ok_int(x_of) and ok_int(y_of) and ok_int(z_of):
                    got = confirm(M, r, a, lambda n, x, c=c, f=f: c * f(n, x))
                    if got: return dict(M=M, r=r, a=a, u=f'{c}*{fname}', x=got[0], y=got[1], z=got[2])
    return None

found = {}
for M in (4, 8, 12, 20, 24, 28, 40, 56, 60, 84, 120, 168, 280, 420, 840):
    for r in range(M):
        if math.gcd(r, M) == 1:
            f = family(M, r)
            if f: found[(M, r)] = f
targets = [t for t in range(840) if math.gcd(t, 840) == 1]
cover = {key: {t for t in targets if t % key[0] == key[1]} for key in found}
chosen, left = [], set(targets)
while left:
    best = max(cover, key=lambda key: (len(cover[key] & left), -key[0]))
    if not cover[best] & left: break
    chosen.append(best); left -= cover[best]
print('families', len(found), 'chosen', len(chosen), [(c[0], c[1]) for c in chosen], 'uncovered', sorted(left))
json.dump(dict(chosen=[found[c] for c in chosen], uncovered=sorted(left)), open(sys.argv[1], 'w'), indent=1)

"""Evidence, not proof: an explicit (x, y, z) with 4/n = 1/x + 1/y + 1/z, each checked in exact fractions.

Mode 'all': every n in 2..N. Mode 'hard': every prime p <= N in Mordell's six classes mod 840 (the only ones the
derived families leave open). a/b = 1/y + 1/z  iff  some divisor d of b**2 has d = -b (mod a): y = (b + d)/a.
"""
import sys, time
from fractions import Fraction
from math import gcd
from sympy import factorint, primerange

def divisors_sq(f):
    ds = [1]
    for p, e in f.items():
        ds = [d * p ** i for d in ds for i in range(2 * e + 1)]
    return ds

def solve(n, xmax=2000):
    for x in range(n // 4 + 1, n // 4 + xmax):
        a, b = 4 * x - n, n * x
        g = gcd(a, b); a //= g; b //= g
        fb = factorint(b)
        for d in divisors_sq(fb):
            if (b + d) % a == 0:
                y = (b + d) // a          # then 1/z = a/b - 1/y
                rest = Fraction(a, b) - Fraction(1, y)
                if rest > 0 and rest.numerator == 1:
                    z = rest.denominator
                    assert Fraction(1, x) + Fraction(1, y) + Fraction(1, z) == Fraction(4, n)
                    return x, y, z
    return None

mode, N = sys.argv[1], int(sys.argv[2]); t = time.time()
HARD = {1, 121, 169, 289, 361, 529}
ns = range(2, N + 1) if mode == 'all' else [p for p in primerange(2, N + 1) if p % 840 in HARD]
missing, worst = [], (0, None)
for n in ns:
    got = solve(n)
    if got is None: missing.append(n); continue
    off = got[0] - n // 4
    if off > worst[0]: worst = (off, (n, got))
print(f'mode={mode} N={N} checked={len(ns)} missing={missing[:10]} largest x - n//4: {worst} seconds={time.time()-t:.1f}')

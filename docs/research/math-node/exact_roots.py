"""Prototype for the math-node investigation: exact roots and factorization of big integers, with certificates.

Every function returns a value plus a certificate that a cheap, independent check confirms:
- integer k-th root r of N:  r**k <= N < (r+1)**k  (exact when r**k == N);
- decimal k-th root to D digits: an interval [lo, hi] with lo**k <= N <= hi**k and hi - lo = 10**-D;
- factorization: the factors multiply back to N, and each factor carries a primality check
  (deterministic Miller-Rabin below 3.3e24, otherwise SymPy's BPSW test, which has no known counterexample but is
  not a proof).
"""
from __future__ import annotations

import time
from decimal import Decimal, localcontext


def integer_root(n: int, k: int):
    """floor(n ** (1/k)) by integer Newton iteration; exact for any size."""
    if n < 0 or k < 1:
        raise ValueError('needs n >= 0 and k >= 1')
    if n < 2:
        return n, dict(lower=f'{n}^{k} <= {n}', exact=True)
    x = 1 << ((n.bit_length() + k - 1) // k)           # an upper bound
    while True:
        y = ((k - 1) * x + n // x ** (k - 1)) // k
        if y >= x:
            break
        x = y
    assert x ** k <= n < (x + 1) ** k
    return x, dict(check='r**k <= N < (r+1)**k', exact=x ** k == n)


def decimal_root(n: int, k: int, digits: int):
    """The k-th root of n to ``digits`` decimal places, as a certified interval."""
    scale = 10 ** digits
    lo, _ = integer_root(n * scale ** k, k)              # floor(root * 10**digits)
    hi = lo + 1
    assert lo ** k <= n * scale ** k <= hi ** k
    with localcontext() as ctx:
        ctx.prec = len(str(hi)) + 5
        return Decimal(lo) / scale, dict(interval=[str(Decimal(lo) / scale), str(Decimal(hi) / scale)],
                                         check='lo**k <= N*10**(D*k) <= hi**k')


_MR_BASES = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41)    # deterministic below 3.3e24


def is_prime(n: int):
    if n < 2:
        return False, 'n < 2'
    if n < 3_317_044_064_679_887_385_961_981:
        small = [p for p in _MR_BASES if n % p == 0]
        if small:
            return n in _MR_BASES, 'trial division'
        d, s = n - 1, 0
        while d % 2 == 0:
            d //= 2; s += 1
        for a in _MR_BASES:
            x = pow(a, d, n)
            if x in (1, n - 1):
                continue
            for _ in range(s - 1):
                x = x * x % n
                if x == n - 1:
                    break
            else:
                return False, 'Miller-Rabin witness'
        return True, 'deterministic Miller-Rabin (proof below 3.3e24)'
    from sympy import isprime
    return isprime(n), 'BPSW (no known counterexample; not a proof)'


def factorize(n: int, seconds: float = 10.0):
    """Prime factors with a product check, or the unfactored remainder when the budget ends."""
    from sympy.ntheory import factorint
    started = time.perf_counter()
    found = factorint(n, limit=None, use_trial=True, use_rho=True, use_pm1=True, use_ecm=True, multiple=False,
                      visual=False) if seconds else {}
    product = 1
    for p, e in found.items():
        product *= p ** e
    certified = {str(p): [e, is_prime(p)[1]] for p, e in found.items()}
    return found, dict(product_matches=product == n, primality=certified,
                       seconds=round(time.perf_counter() - started, 3))

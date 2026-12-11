"""The three remaining candidate attacks, on TOY / WEAK parameters, each verified by d*G == Q on its curve.

  - Pollard's rho        -- generic DLP, sqrt-time; feasible only at small order (infeasible at 256-bit).
  - Pohlig-Hellman       -- smooth group order factored into small primes + CRT; inapplicable to secp256k1
                            (prime order), demonstrable only on a smooth-order curve.
  - Invalid-curve attack -- a static-ECDH oracle that skips point validation leaks d mod small primes via
                            small-order points on curves sharing a; CRT recovers d. An implementation flaw.

All are run on small curves so they complete instantly. They do NOT threaten secp256k1; they illustrate the
mechanisms and the reasons each is blocked on a real curve. Verified; advisory; UNVERIFIED_HYPOTHESIS.
"""
from __future__ import annotations

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from toy_ec import Curve, factorize  # noqa: E402


# ----------------------------- subgroup solvers -----------------------------
def bsgs(curve, G, Q, order):
    """Baby-step giant-step DLP in <G> of given order. Returns d with d*G == Q, or None."""
    import math
    m = int(math.isqrt(order)) + 1
    table, cur = {}, None
    for j in range(m):
        table.setdefault(cur, j)
        cur = curve.add(cur, G)
    factor = curve.mul(m, G)
    neg_factor = None if factor is None else (factor[0], (-factor[1]) % curve.p)
    gamma = Q
    for i in range(m):
        key = gamma
        if key in table:
            return (i * m + table[key]) % order
        gamma = curve.add(gamma, neg_factor)
    return None


def pollard_rho(curve, G, Q, order, rng, tries=20):
    """Pollard's rho for the DLP in a cyclic group <G> of prime `order`. Returns d with d*G == Q."""
    n = order
    for _ in range(tries):
        def step(X, a, b):
            if X is None:
                s = 0
            else:
                s = X[0] % 3
            if s == 0:
                return curve.add(X, Q), a, (b + 1) % n
            if s == 1:
                return curve.add(X, X), (2 * a) % n, (2 * b) % n
            return curve.add(X, G), (a + 1) % n, b

        a0, b0 = rng.randrange(n), rng.randrange(n)
        X = curve.add(curve.mul(a0, G), curve.mul(b0, Q))
        a, b = a0, b0
        A, B, Xh = a, b, X
        for _ in range(8 * n):
            X, a, b = step(X, a, b)
            Xh, A, B = step(*step(Xh, A, B))
            if X == Xh:
                db = (b - B) % n
                if db == 0:
                    break
                d = (A - a) * pow(db, -1, n) % n
                if curve.mul(d, G) == Q:
                    return d
                break
    return None


def pohlig_hellman(curve, G, Q, order):
    """Pohlig-Hellman: solve the DLP per prime-power subgroup and CRT. Returns d with d*G == Q."""
    factors = factorize(order)
    residues, moduli = [], []
    for q, e in factors.items():
        pe = q ** e
        Gi = curve.mul(order // pe, G)       # generator of the order-pe subgroup
        Qi = curve.mul(order // pe, Q)
        di = bsgs(curve, Gi, Qi, pe)
        if di is None:
            return None
        residues.append(di % pe)
        moduli.append(pe)
    return _crt(residues, moduli) % order


def invalid_curve_attack(p, a, real_curve, G, Q, d_secret, rng):
    """Static-ECDH oracle O(P)=d*P that does NOT validate P is on the real curve. Recover d via small-order
    points on curves E(a, b') that share the addition law. Returns d with d*G == Q on the real curve."""
    def oracle(P):                           # the vulnerable server: no on-curve check, uses only (p, a)
        return real_curve.mul(d_secret, P)

    real_order = real_curve.order()
    residues, moduli, used, prod = [], [], set(), 1
    b = 0
    while prod <= real_order and b < p + 50:
        b += 1
        E = Curve(p, a, b)
        if (4 * a * a * a + 27 * b * b) % p == 0:
            continue
        o = E.order()
        for q in factorize(o):
            if q in used or q < 3 or q > 60:
                continue
            P = E.mul(o // q, E.random_point(rng))   # a point of exact order q (if non-identity)
            if P is None or E.mul(q, P) is not None:
                continue
            out = oracle(P)                          # = (d mod q) * P, computed in E(a,b)'s group
            dq = next((j for j in range(q) if E.mul(j, P) == out), None)
            if dq is None:
                continue
            residues.append(dq)
            moduli.append(q)
            used.add(q)
            prod *= q
            break
    d = _crt(residues, moduli) % prod if moduli else None
    ok = d is not None and real_curve.mul(d, G) == Q
    return dict(recovered=d, verified=ok, primes=sorted(used), product=prod, real_order=real_order)


def _crt(res, mod):
    from math import prod
    M = prod(mod)
    x = 0
    for r, m in zip(res, mod):
        Mi = M // m
        x += r * Mi * pow(Mi, -1, m)
    return x % M

"""Tiny generic short-Weierstrass elliptic-curve arithmetic over a small prime field, for the weak-parameter
attack demos (Pollard rho, Pohlig-Hellman, invalid-curve). Small primes only -- point counting is O(p)."""
from __future__ import annotations


def legendre(a, p):
    a %= p
    if a == 0:
        return 0
    return 1 if pow(a, (p - 1) // 2, p) == 1 else -1


class Curve:
    """y^2 = x^3 + a x + b over F_p.  Points are (x, y) tuples or None (point at infinity)."""

    def __init__(self, p, a, b):
        self.p, self.a, self.b = p, a % p, b % p

    def is_on(self, P):
        if P is None:
            return True
        x, y = P
        return (y * y - (x * x * x + self.a * x + self.b)) % self.p == 0

    def add(self, P, Q):
        p, a = self.p, self.a
        if P is None:
            return Q
        if Q is None:
            return P
        x1, y1 = P
        x2, y2 = Q
        if x1 == x2 and (y1 + y2) % p == 0:
            return None
        if P == Q:
            lam = (3 * x1 * x1 + a) * pow(2 * y1 % p, -1, p) % p
        else:
            lam = (y2 - y1) * pow((x2 - x1) % p, -1, p) % p
        x3 = (lam * lam - x1 - x2) % p
        return (x3, (lam * (x1 - x3) - y1) % p)

    def mul(self, k, P):
        R = None
        if k < 0:
            k = -k
            P = None if P is None else (P[0], (-P[1]) % self.p)
        while k:
            if k & 1:
                R = self.add(R, P)
            P = self.add(P, P)
            k >>= 1
        return R

    def order(self):
        """Number of points on the curve (p small): 1 + sum_x (#y with y^2 = rhs)."""
        p = self.p
        n = 1
        for x in range(p):
            rhs = (x * x * x + self.a * x + self.b) % p
            if rhs == 0:
                n += 1
            elif legendre(rhs, p) == 1:
                n += 2
        return n

    def random_point(self, rng):
        p = self.p
        while True:
            x = rng.randrange(p)
            rhs = (x * x * x + self.a * x + self.b) % p
            if rhs == 0:
                return (x, 0)
            if legendre(rhs, p) == 1:
                y = pow(rhs, (p + 1) // 4, p) if p % 4 == 3 else _tonelli(rhs, p)
                if (y * y) % p == rhs:
                    return (x, y)

    def point_order(self, P, group_order, factors):
        """Order of P given the group order and its prime factorization {prime: exp}."""
        o = group_order
        for q, e in factors.items():
            for _ in range(e):
                if self.mul(o // q, P) is None:
                    o //= q
                else:
                    break
        return o


def factorize(n):
    f, d = {}, 2
    while d * d <= n:
        while n % d == 0:
            f[d] = f.get(d, 0) + 1
            n //= d
        d += 1
    if n > 1:
        f[n] = f.get(n, 0) + 1
    return f


def _tonelli(n, p):
    """Square root mod p (p odd prime), for p % 4 == 1 cases."""
    n %= p
    if legendre(n, p) != 1:
        return 0
    q, s = p - 1, 0
    while q % 2 == 0:
        q //= 2
        s += 1
    z = 2
    while legendre(z, p) != -1:
        z += 1
    m, c, t, r = s, pow(z, q, p), pow(n, q, p), pow(n, (q + 1) // 2, p)
    while t != 1:
        i, t2 = 0, t
        while t2 != 1:
            t2 = t2 * t2 % p
            i += 1
        b = pow(c, 1 << (m - i - 1), p)
        m, c, t, r = i, b * b % p, t * b * b % p, r * b % p
    return r

"""Run the three weak-parameter attacks and verify each by d*G == Q. Writes output/ecdsa/graph/weak-attacks.json.

These are toy-curve demonstrations of mechanisms the close-guess catalog listed as candidates. They do NOT
threaten secp256k1 -- each note says why it is blocked there. Advisory; UNVERIFIED_HYPOTHESIS; index_write off.
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parent))
from toy_ec import Curve, factorize  # noqa: E402
import weak_attacks as W  # noqa: E402


def _is_prime(n):
    return n > 1 and all(n % d for d in range(2, int(n ** 0.5) + 1))


def find_curve(p, want, rng, tries=4000):
    """want(order, factors) -> bool. Returns (Curve, order, factors, generator)."""
    for _ in range(tries):
        a, b = rng.randrange(p), rng.randrange(p)
        if (4 * a * a * a + 27 * b * b) % p == 0:
            continue
        E = Curve(p, a, b)
        o = E.order()
        f = factorize(o)
        if want(o, f):
            G = E.random_point(rng)
            if G is not None:
                return E, o, f, G
    return None


def main():
    rng = random.Random(1234567)
    out = HERE.parents[3] / "output" / "ecdsa" / "graph" / "weak-attacks.json"
    results = []
    print("Weak-parameter attacks on TOY curves (verify d*G == Q). None threatens secp256k1.")
    print("=" * 90)

    # 1) Pollard's rho on a prime-order curve
    p1 = 1019
    found = find_curve(p1, lambda o, f: _is_prime(o) and 500 <= o <= 4000, rng)
    E, n, _, G = found
    d = 1 + rng.randrange(n - 1)
    Q = E.mul(d, G)
    rec = W.pollard_rho(E, G, Q, n, rng)
    ok = rec is not None and E.mul(rec, G) == Q
    results.append(dict(attack="Pollard rho", curve=f"y^2=x^3+{E.a}x+{E.b} mod {p1}",
                        order=n, prime_order=True, secret=d, recovered=rec, verified=ok,
                        secp256k1="infeasible: ~2^128 work at 256-bit prime order"))
    print(f"  Pollard rho      : order={n} (prime)  secret={d}  recovered={rec}  verified={ok}")

    # 2) Pohlig-Hellman on a smooth-order curve
    p2 = 1013
    found = find_curve(p2, lambda o, f: max(f) <= 31 and len(f) >= 2 and o >= 200, rng)
    E2, o2, f2, G2 = found
    ordG = E2.point_order(G2, o2, f2)
    f2g = factorize(ordG)
    d2 = 1 + rng.randrange(ordG - 1)
    Q2 = E2.mul(d2, G2)
    rec2 = W.pohlig_hellman(E2, G2, Q2, ordG)
    ok2 = rec2 is not None and E2.mul(rec2, G2) == Q2
    results.append(dict(attack="Pohlig-Hellman", curve=f"y^2=x^3+{E2.a}x+{E2.b} mod {p2}",
                        group_order=o2, subgroup_order=ordG, smooth_factors=f2g,
                        secret=d2, recovered=rec2, verified=ok2,
                        secp256k1="inapplicable: secp256k1 has prime order (no small subgroups)"))
    print(f"  Pohlig-Hellman   : ord(G)={ordG} = {f2g}  secret={d2}  recovered={rec2}  verified={ok2}")

    # 3) Invalid-curve attack against a static-ECDH oracle that skips point validation
    p3 = 1019
    found = find_curve(p3, lambda o, f: o >= 300, rng)
    E3, o3, f3, G3 = found
    ordG3 = E3.point_order(G3, o3, f3)
    d3 = 1 + rng.randrange(ordG3 - 1)
    Q3 = E3.mul(d3, G3)
    res3 = W.invalid_curve_attack(p3, E3.a, E3, G3, Q3, d3, rng)
    results.append(dict(attack="Invalid-curve", curve=f"y^2=x^3+{E3.a}x+b mod {p3}",
                        secret=d3, recovered=res3["recovered"], verified=res3["verified"],
                        small_order_primes=res3["primes"], crt_product=res3["product"],
                        secp256k1="blocked by validating that input points lie on the real curve"))
    print(f"  Invalid-curve    : secret={d3}  recovered={res3['recovered']}  verified={res3['verified']}  "
          f"via small-order primes {res3['primes']}")

    print("=" * 90)
    ok_all = sum(r["verified"] for r in results)
    print(f"{ok_all}/3 toy-curve attacks recovered the key exactly. Each is blocked on secp256k1 (see notes).")
    out.write_text(json.dumps(dict(schema="weak-attacks-v1", claim_status="UNVERIFIED_HYPOTHESIS",
                                   index_write=False, results=results), indent=2))
    print(f"Receipt: {out}")


if __name__ == "__main__":
    main()

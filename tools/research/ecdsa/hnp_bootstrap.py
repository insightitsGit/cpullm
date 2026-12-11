"""Consume the leaks, loop to get more: a bounded self-feeding HNP recovery loop.

Two kinds of "get more", both verified against the curve:

1. GET MORE LEAKS UNTIL IT CRACKS. You rarely know up front how many leaked signatures the lattice needs.
   So we consume them in a bounded loop: reduce the lattice on the signatures collected so far, and if the
   key does not pop out, pull in `step` more leaked signatures and retry. The loop stops the instant
   d*G == Q verifies -- which tells us the *minimum* number of leaks this instance actually needed -- and is
   hard-capped by a signature ceiling and a wall-clock budget (no unbounded recursion).

2. CONSUME d TO GET MORE SECRET. One recovered key unlocks far more than itself. For every signature we
   consumed, k = s^-1 * (h + r*d) mod n reconstructs the FULL 256-bit nonce from only the few leaked bits we
   started with, each checked by (k*G).x mod n == r. So a handful of leaked bits per signature, once the key
   is consumed, yields every complete nonce -- orders of magnitude more secret material than was ever leaked.

It recovers secrets only from a nonce defect; it does NOT break the ECDLP.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import hnp_lattice as H

OUT = Path(__file__).resolve().parents[3] / "output" / "ecdsa" / "graph" / "hnp-bootstrap.json"


def recover_full_nonces(sigs, d):
    """Consume a recovered key d to reconstruct every full nonce; verify each by (k*G).x mod n == r."""
    out = []
    for s in sigs:
        k = H._inv(s["s"], H.N) * (s["h"] + s["r"] * d) % H.N
        ok = H.scalar_mul(k)[0] % H.N == s["r"]
        out.append(dict(k=hex(k), verified=bool(ok)))
    return out


def bootstrap_recover(pool, leak, Q, *, start, step, max_sigs, blocks=(0, 20, 30), budget=600):
    """Bounded loop: consume more leaked signatures until d*G == Q, then consume d to recover full nonces."""
    nonce_bits = 256 - leak
    deadline = time.monotonic() + budget
    trail = []
    m = min(start, len(pool), max_sigs)
    while True:
        batch = pool[:m]
        res = H.recover_progressive(batch, nonce_bits, Q, blocks=blocks, deadline=deadline)
        trail.append(dict(signatures_consumed=m, leaked_bits_in=leak * m,
                          verified=res["verified"], reducer=res["reducer"]))
        if res["verified"]:
            d = int(res["recovered_d"], 16)
            nonces = recover_full_nonces(batch, d)
            full_ok = sum(1 for n in nonces if n["verified"])
            return dict(
                recovered=True,
                leaked_bits=leak,
                min_signatures=m,
                recovered_d=res["recovered_d"],
                leaked_bits_consumed=leak * m,
                full_nonces_recovered=full_ok,
                secret_bits_out=256 * full_ok + 256,  # every full nonce + the key itself
                amplification=round((256 * full_ok + 256) / max(1, leak * m), 1),
                reducer=res["reducer"],
                trail=trail,
            )
        if m >= max_sigs or m >= len(pool) or time.monotonic() >= deadline:
            return dict(recovered=False, leaked_bits=leak, min_signatures=None,
                        reason=("budget" if time.monotonic() >= deadline else "signature-cap"),
                        trail=trail)
        m += step


def _write(receipt):
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(receipt, indent=2))


def main():
    import secrets
    d = 1 + secrets.randbelow(H.N - 1)
    Q = H.scalar_mul(d)
    receipt = dict(
        target="secp256k1 biased-nonce HNP, self-feeding bootstrap loop",
        note="synthetic; success = d*G == Q and every nonce checked by (k*G).x == r; exploits a nonce defect, not the ECDLP",
        cases=[],
    )
    # (leak bits, start, step, max_sigs, blocks, budget) -- moderate leaks so the loop finishes promptly.
    cases = [
        (12, 8, 8, 64, (0,), 300),
        (8, 16, 8, 96, (0,), 400),
    ]
    print("HNP bootstrap: consume leaks in a bounded loop, then consume d for every full nonce")
    print("=" * 92)
    for leak, start, step, max_sigs, blocks, budget in cases:
        nonce_bits = 256 - leak
        pool = H.make_biased_instance(d, max_sigs, nonce_bits)
        print(f"\nleak={leak} bit(s): start={start} step={step} cap={max_sigs} blocks={blocks}")
        res = bootstrap_recover(pool, leak, Q, start=start, step=step, max_sigs=max_sigs,
                                blocks=blocks, budget=budget)
        receipt["cases"].append(res)
        _write(receipt)
        for t in res["trail"]:
            print(f"    consumed {t['signatures_consumed']:>3} sigs ({t['leaked_bits_in']:>4} leaked bits)"
                  f" -> verified={t['verified']} [{t['reducer']}]")
        if res["recovered"]:
            print(f"  -> cracked at {res['min_signatures']} sigs; consumed {res['leaked_bits_consumed']} leaked bits,"
                  f" recovered {res['full_nonces_recovered']} full nonces + key"
                  f" = {res['secret_bits_out']} secret bits ({res['amplification']}x amplification)")
        else:
            print(f"  -> not recovered within budget (reason={res['reason']})")
    ok = sum(1 for c in receipt["cases"] if c["recovered"])
    receipt["summary"] = dict(cases=len(receipt["cases"]), recovered=ok)
    _write(receipt)
    print("=" * 92)
    print(f"recovered {ok}/{len(receipt['cases'])} cases -> {OUT}")


if __name__ == "__main__":
    main()

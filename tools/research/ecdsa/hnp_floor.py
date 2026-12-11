"""How low can the lattice go? Find the verified floor of leaked bits per nonce on secp256k1.

The 1- and 2-bit attempts (hnp_1_2_bits.py) did not recover within a single-core budget: the balanced
HNP lattice needs N^2-scaled (512-bit) entries, so plain LLL already costs ~10-20 min at these dimensions
and leaves little room for the strong BKZ the low-bit regime demands. Here we concentrate the budget on
ONE strong BKZ block per case (after the mandatory LLL), use the smallest signature count that clears the
information threshold (m ~ 256/leak + margin) to keep the dimension down, and sweep leak = 4 -> 3 -> 2 to
record the lowest leak this machine can actually recover, every success checked by d*G == Q.

This maps a feasibility boundary; it does not break the ECDLP. For <=1 leaked bit the lattice stops being
the right tool -- that regime belongs to Bleichenbacher's FFT attack (LadderLeak), a different computation.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import hnp_lattice as H

OUT = Path(__file__).resolve().parents[3] / "output" / "ecdsa" / "graph" / "hnp-floor.json"

# (leaked_bits, signatures, BKZ block schedule, wall budget seconds). Recentering (default) is worth ~1 bit,
# so these effective leaks are ~one higher. m kept just above 256/leak to hold the dimension down.
CASES = [
    (6, 50, (0, 20), 400),
    (5, 66, (0, 20, 30), 800),
    (4, 85, (0, 25, 35), 1600),
    (3, 110, (0, 30, 40), 2800),
    (2, 140, (0, 35, 45), 3600),
]


def _write(r):
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(r, indent=2))


def main():
    try:
        import fpylll  # noqa: F401
    except Exception:
        print("fpylll unavailable")
        _write(dict(note="fpylll unavailable", cases=[]))
        return
    import secrets
    d = 1 + secrets.randbelow(H.N - 1)
    Q = H.scalar_mul(d)
    receipt = dict(
        target="secp256k1 biased-nonce HNP feasibility floor",
        note="synthetic; success = d*G == Q; one strong BKZ block per case; recovers only from a nonce defect, not the ECDLP",
        cases=[],
    )
    print("HNP feasibility floor sweep (leak 4 -> 3 -> 2, verify d*G == Q)")
    print("=" * 84)
    floor = None
    for leak, m, blocks, budget in CASES:
        nonce_bits = 256 - leak
        print(f"\nleak={leak} bit(s): sigs={m} blocks={blocks} budget={budget}s (recentered)")
        sigs = H.make_biased_instance(d, m, nonce_bits)
        t0 = time.monotonic()
        res = H.recover_progressive(sigs, nonce_bits, Q, blocks=blocks, deadline=t0 + budget)
        res["leaked_bits"] = leak
        res["wall_seconds"] = round(time.monotonic() - t0, 2)
        receipt["cases"].append(res)
        _write(receipt)
        for st in res.get("stages", []):
            print(f"    {st}")
        print(f"  -> verified={res['verified']} wall={res['wall_seconds']}s")
        if res["verified"]:
            floor = leak  # lower is better; keep the smallest that worked
    receipt["verified_floor_bits"] = floor
    _write(receipt)
    print("=" * 84)
    print(f"verified floor = {floor} leaked bits -> {OUT}")


if __name__ == "__main__":
    main()

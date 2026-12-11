"""Push the biased-nonce HNP lattice attack down to 1-2 leaked bits per nonce -- the genuinely hard,
real-world regime (Minerva / LadderLeak live here).

Fewer leaked bits per signature means each signature constrains the key less, so you need many more of
them: the number of signatures must exceed ~256/ell for an ell-bit leak (so ~128 for a 2-bit leak,
~256 for a 1-bit leak), and the lattice dimension grows with the signature count, which in turn needs
progressively stronger BKZ reduction. We attempt leak=2 then leak=1 with progressive BKZ under a per-case
wall-clock budget, verify every recovered key against d*G == Q, and write a receipt that records exactly
which cases recovered within the budget and which ran out of time -- no case is reported as a success
unless the curve check passed.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import hnp_lattice as H

OUT = Path(__file__).resolve().parents[3] / "output" / "ecdsa" / "graph" / "hnp-1-2-bits.json"

# (leaked_bits, num_signatures, BKZ block schedule, wall-clock budget seconds)
CASES = [
    (2, 160, (0, 20, 30, 40), 900),
    (1, 330, (0, 20, 30, 40, 45), 2400),
]


def _write(receipt):
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(receipt, indent=2))


def main():
    try:
        import fpylll  # noqa: F401
    except Exception:
        print("fpylll not available; the 1-2 bit regime needs BKZ. Install fpylll+cysignals first.")
        _write(dict(note="fpylll unavailable", cases=[]))
        return

    import secrets
    d = 1 + secrets.randbelow(H.N - 1)
    Q = H.scalar_mul(d)
    receipt = dict(
        target="secp256k1 biased-nonce HNP, 1-2 leaked bits per nonce",
        note="synthetic instance; success = d*G == Q; recovers key only from a nonce defect, not from breaking ECDLP",
        secret_known_to_harness=hex(d),
        cases=[],
    )
    print("HNP down to 1-2 leaked bits (recover d, verify d*G == Q)")
    print("=" * 84)
    for leak, m, blocks, budget in CASES:
        nonce_bits = 256 - leak
        print(f"\nleak={leak} bit(s), signatures={m}, blocks={blocks}, budget={budget}s")
        sigs = H.make_biased_instance(d, m, nonce_bits)
        t0 = time.monotonic()
        res = H.recover_progressive(sigs, nonce_bits, Q, blocks=blocks, deadline=t0 + budget)
        res["leaked_bits"] = leak
        res["wall_seconds"] = round(time.monotonic() - t0, 2)
        res.pop("secret_known_to_harness", None)
        receipt["cases"].append(res)
        _write(receipt)  # incremental: keep whatever finished even if a later case is killed
        for st in res.get("stages", []):
            print(f"    {st}")
        print(f"  -> verified={res['verified']} reducer={res['reducer']} wall={res['wall_seconds']}s")
    ok = sum(1 for c in receipt["cases"] if c["verified"])
    receipt["summary"] = dict(cases=len(receipt["cases"]), recovered=ok)
    _write(receipt)
    print("=" * 84)
    print(f"recovered {ok}/{len(receipt['cases'])} cases within budget -> {OUT}")


if __name__ == "__main__":
    main()

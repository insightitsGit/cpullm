"""HNP lattice recovery in the realistic FEW-LEAKED-BIT regime (the Minerva / LadderLeak class).

The pure-Python exact LLL only reaches generously-leaked nonces over a few signatures. With fpylll's
LLL+BKZ we push to a handful of leaked bits over many signatures -- the regime of real side-channel
attacks. Still synthetic (we generate the key and the bias) and still checked against d*G == Q; it recovers
a key only from biased nonces and does NOT break the ECDLP.

Requires fpylll (optional accelerator): `pip install fpylll cysignals`. Without it the module falls back to
the exact LLL, which is too slow for these dimensions -- the driver says so and stops.
"""
from __future__ import annotations

import json
import secrets
import signal
import sys
import time
from pathlib import Path


class _Timeout(Exception):
    pass


def _run_capped(fn, seconds):
    """Run fn() but abort after `seconds` wall-clock (SIGALRM, main thread, Linux)."""
    def _raise(signum, frame):
        raise _Timeout()
    old = signal.signal(signal.SIGALRM, _raise)
    signal.alarm(int(seconds))
    try:
        return fn()
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, old)

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parent))
import hnp_lattice as H  # noqa: E402


def main():
    try:
        import fpylll  # noqa: F401
    except Exception:
        print("fpylll not installed; the few-bit regime needs it (pip install fpylll cysignals).")
        print("The exact-LLL path in hnp_lattice.py still verifies the generously-leaked cases.")
        return

    out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parents[3] / "output" / "ecdsa" / "graph" / "hnp-fewbits.json"
    d = 1 + secrets.randbelow(H.N - 1)
    Q = H.scalar_mul(d)

    # (signatures, leaked MSBs, BKZ block, per-case seconds cap). More signatures give LLL margin so a
    # modest block suffices and reduction stays fast. Receipt written after EACH case; a case that exceeds
    # its cap is recorded as timed-out and the run continues -- the result stays bounded and honest.
    cases = [(50, 8, 10, 60), (90, 6, 14, 90), (140, 4, 16, 120)]
    results = []
    print("HNP few-leaked-bit recovery on synthetic secp256k1 (fpylll LLL+BKZ; verify d*G == Q)")
    print("=" * 90)
    for m, leak, blk, cap in cases:
        nonce_bits = 256 - leak
        sigs = H.make_biased_instance(d, m, nonce_bits)
        t0 = time.time()
        try:
            res = _run_capped(lambda: H.recover_from_bias(sigs, nonce_bits, Q, bkz_block=blk), cap)
        except _Timeout:
            res = dict(recovered_d=None, verified=False, reducer=f"fpylll-BKZ(block={blk})",
                       signatures=m, nonce_bits=nonce_bits, leaked_msbs=leak, timed_out=cap)
        res["seconds"] = round(time.time() - t0, 1)
        res["exact"] = (res.get("recovered_d") == hex(d))
        results.append(res)
        tag = f"TIMED OUT >{cap}s" if res.get("timed_out") else f"{res['reducer']}, {res['seconds']}s"
        print(f"  m={m:3}  leak={leak} MSB/nonce  block={blk:2}: "
              f"verified={res['verified']}  exact={res['exact']}  [{tag}]")
        out.write_text(json.dumps(dict(schema="hnp-fewbits-v1", claim_status="UNVERIFIED_HYPOTHESIS",
                                       index_write=False, curve="secp256k1", cases=results), indent=2))
    print("=" * 90)
    ok = sum(r["verified"] for r in results)
    print(f"{ok}/{len(results)} few-bit regimes recovered the key exactly. "
          f"Real attack on secp256k1 whenever nonces are biased; does not break the ECDLP.")
    out.write_text(json.dumps(dict(schema="hnp-fewbits-v1", claim_status="UNVERIFIED_HYPOTHESIS",
                                   index_write=False, curve="secp256k1", cases=results), indent=2))
    print(f"Receipt: {out}")


if __name__ == "__main__":
    main()

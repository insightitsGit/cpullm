"""Differential fault analysis (DFA) on ECDSA -- a real, executable verifier for the fault-injection chain.

Fault model (loop-abort / nonce-glitch class): the signer produces a correct signature with nonce k and a
faulty signature whose nonce is k + e for a KNOWN (small) error e -- e.g. deterministic ECDSA signs the same
message with the same k and a glitch perturbs the ephemeral value by a known amount. From the two signatures
the private key falls out of one linear equation:

    s1·k       = h1 + r1·d                      (correct)
    s2·(k + e) = h2 + r2·d                       (faulty, r2 = x((k+e)·G) is published)
  =>  d = (h2 - s2·s1^-1·h1 - s2·e) / (s2·s1^-1·r1 - r2)   (mod n)

If only a BOUND on e is known, search e over the range and keep the d that satisfies d·G == Q. This recovers
a key only when the signer can be fault-injected; it does NOT break the ECDLP. Synthetic + curve-checked.

Self-contained: reuses the exact-integer secp256k1 arithmetic in hnp_lattice.py.
"""
from __future__ import annotations

import secrets
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hnp_lattice as H  # noqa: E402

N = H.N


def make_fault_instance(d, e):
    """A correct signature and a faulty one whose nonce is k+e, on distinct messages."""
    k = 1 + secrets.randbelow(N - 2)
    r1 = H.scalar_mul(k)[0] % N
    h1 = 1 + secrets.randbelow(N - 1)
    s1 = H._inv(k, N) * (h1 + r1 * d) % N
    kf = (k + e) % N
    r2 = H.scalar_mul(kf)[0] % N
    h2 = 1 + secrets.randbelow(N - 1)
    s2 = H._inv(kf, N) * (h2 + r2 * d) % N
    return dict(correct=dict(r=r1, s=s1, h=h1), faulty=dict(r=r2, s=s2, h=h2))


def _solve(c, f, e):
    r1, s1, h1 = c["r"], c["s"], c["h"]
    r2, s2, h2 = f["r"], f["s"], f["h"]
    a = s2 * H._inv(s1, N) % N
    num = (h2 - a * h1 - s2 * e) % N
    den = (a * r1 - r2) % N
    if den == 0:
        return None
    return num * H._inv(den, N) % N


def recover_dfa(inst, Q, *, e=None, e_bound=0):
    """Recover d. With e known, one solve; with only a bound, search e in [-e_bound, e_bound]. Verify d*G==Q."""
    c, f = inst["correct"], inst["faulty"]
    tried = 0
    candidates = [e] if e is not None else range(-e_bound, e_bound + 1)
    for ev in candidates:
        tried += 1
        d = _solve(c, f, ev)
        if d is not None and H.scalar_mul(d) == Q:
            return dict(recovered_d=hex(d), curve_check=True, verified=True,
                        fault_error=ev, searched=tried,
                        precondition="a correct + a faulty signature whose nonce differs by a known/bounded e")
    return dict(recovered_d=None, curve_check=False, verified=False, searched=tried,
                precondition="a correct + a faulty signature whose nonce differs by a known/bounded e")


if __name__ == "__main__":
    import json
    import time

    d = 1 + secrets.randbelow(N - 1)
    Q = H.scalar_mul(d)
    out = []
    print("Differential fault analysis on synthetic secp256k1 (recover d, verify d*G == Q)")
    print("=" * 82)

    # (1) known fault magnitude
    e = 1 + secrets.randbelow(1 << 20)
    inst = make_fault_instance(d, e)
    r = recover_dfa(inst, Q, e=e)
    r["exact"] = (r["recovered_d"] == hex(d))
    out.append(dict(mode="known fault e", **r))
    print(f"  known e           : verified={r['verified']}  exact={r['exact']}  (e={e})")

    # (2) fault magnitude only bounded -> search
    e2 = 1 + secrets.randbelow(500)
    inst2 = make_fault_instance(d, e2)
    t0 = time.time()
    r2 = recover_dfa(inst2, Q, e_bound=1000)
    r2["exact"] = (r2["recovered_d"] == hex(d))
    r2["seconds"] = round(time.time() - t0, 2)
    out.append(dict(mode="bounded e (search)", **r2))
    print(f"  bounded e (search): verified={r2['verified']}  exact={r2['exact']}  "
          f"(true e={e2}, found e={r2.get('fault_error')}, {r2['searched']} tried, {r2['seconds']}s)")

    print("=" * 82)
    print("Recovery is REAL but conditional on fault injection into the signer; it does not break the ECDLP.")
    receipt = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[3] / "output" / "ecdsa" / "graph" / "dfa.json"
    receipt.write_text(json.dumps(dict(schema="dfa-v1", claim_status="UNVERIFIED_HYPOTHESIS",
                                       index_write=False, curve="secp256k1", cases=out), indent=2))
    print(f"Receipt: {receipt}")

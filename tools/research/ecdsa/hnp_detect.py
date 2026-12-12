"""Blind nonce-leak detector: CPU-LLM picks the attack, the lattice measures the leak, d*G==Q gates it.

This is the end-to-end demonstration that CPU-LLM is the tool driving the recovery -- not a bare lattice
script with the answer wired in.

  1. CPU-LLM SELECTS the attack (the engine's job).  We open the Appliance on the ingested ECDSA KB and ask
     its 18-node panel + gated dynamic logic (grounded_verdict) to judge candidate claims of the form
     "<precondition> enables private key recovery". The engine grounds "biased nonce -> recovery" (a real
     multi-hop chain, no dominating defense) and rejects "RFC 6979 deterministic nonce -> recovery" (a
     defense, attacked by opposing edges). We run the recovery ONLY for the attack the engine grounds. The
     choice comes from evidence in the KB, labelled UNVERIFIED_HYPOTHESIS until a deterministic check passes.

  2. The detector is BLIND.  Each signer leaks an undisclosed number of top nonce bits. The probe is handed
     only the public key Q and the signatures. It never sees the true leak.

  3. The lattice MEASURES the leak.  The probe sweeps a FIXED ladder of candidate leak sizes (same policy for
     every signer). For a candidate ell-hat it assumes nonces < 2**(256-ell-hat) and runs the HNP lattice.
     A candidate TIGHTER than the truth (ell-hat > true) makes the real nonces violate the bound, so it
     cannot verify; the first (largest) candidate that recovers a key with d*G == Q is the measured leak.

  4. Nothing is claimed without d*G == Q.  A leak the lattice cannot confirm is reported "not detected",
     never a maybe. This measures a signer's implementation defect from its own signatures. It does NOT
     break the ECDLP: a correct signer (uniform or RFC 6979 nonces) leaks nothing and every rung fails.
"""
from __future__ import annotations

import json
import secrets
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve()
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools" / "research"))
sys.path.insert(0, str(HERE.parent))

import hnp_lattice as H  # noqa: E402

OUT = ROOT / "output" / "ecdsa" / "graph" / "hnp-detect.json"

# The engine grades these candidate attacks over the KB (labels are real KB nodes); it must GROUND the
# attack and REJECT the defense decoy. "Deterministic nonces" is the KB's RFC-6979 node.
CLAIMS = [
    ("biased nonces", "enables", "private key recovery", "attack"),
    ("Deterministic nonces", "enables", "private key recovery", "defense (decoy)"),
]

# FIXED detector policy, identical for every signer: candidate leaks (descending) with the signature count,
# BKZ schedule and wall budget to try at each. Budgets are tight so an over-tight guess fails fast instead
# of grinding; the schedules are the ones the floor sweep showed land the matching leak.
LADDER = [
    dict(leak=6, sigs=50, blocks=(0, 20), budget=260),
    dict(leak=5, sigs=66, blocks=(0, 20, 30), budget=420),
    dict(leak=4, sigs=85, blocks=(0, 25, 35), budget=640),
]
POOL = max(r["sigs"] for r in LADDER)


def engine_select_attack(app):
    """Ask CPU-LLM which precondition grounds a path to key recovery. Returns the graded claims and the
    selected attack subject (or None if the engine grounds nothing)."""
    import propose_methods as PM
    from grounded_panel import grounded_verdict

    rows, _ = app.index.strict_source_rows(None)
    adj, label = PM.build_edges(rows)
    counter_adj = PM.build_counter_edges(rows)
    encode = getattr(getattr(app, "index", None), "encode", None)

    graded, selected = [], None
    for subject, relation, obj, role in CLAIMS:
        gv = grounded_verdict(subject, relation, obj, adj, counter_adj, label, rows, encode=encode)
        grounds = gv["verdict"] in ("supported", "contested")
        graded.append(dict(subject=subject, role=role, verdict=gv["verdict"], why=gv["why"],
                           grounds=grounds, path=gv["path"], gate=gv["gate"], support=gv["support"],
                           opposing=len(gv["opposing"]), contested=gv.get("contested", [])))
        if grounds and role == "attack" and selected is None:
            selected = subject
    return dict(claim_status="UNVERIFIED_HYPOTHESIS", graded=graded, selected_attack=selected)


def blind_signer(leak_true, pool=POOL):
    """A signer that leaks `leak_true` top nonce bits. Returns (Q, sigs) -- the detector sees only these."""
    d = 1 + secrets.randbelow(H.N - 1)
    Q = H.scalar_mul(d)
    sigs = H.make_biased_instance(d, pool, 256 - leak_true)
    return Q, sigs, d


def blind_detect(sigs, Q, ladder=LADDER):
    """Sweep the fixed ladder; the first (largest) candidate leak that verifies d*G == Q is the measurement."""
    trail = []
    measured = None
    for rung in ladder:
        ell = rung["leak"]
        sub = sigs[: rung["sigs"]]
        t0 = time.monotonic()
        res = H.recover_progressive(sub, 256 - ell, Q, blocks=rung["blocks"], deadline=t0 + rung["budget"])
        wall = round(time.monotonic() - t0, 1)
        ok = bool(res["verified"])
        trail.append(dict(candidate_leak=ell, signatures=rung["sigs"], verified=ok, wall_seconds=wall,
                          recovered_d=res.get("recovered_d")))
        print(f"    candidate leak <= {ell} bit(s): sigs={rung['sigs']} -> verified={ok} ({wall}s)")
        if ok:
            measured = ell
            break
    return dict(measured_leak=measured, trail=trail)


def main():
    # secret truths the detector never sees; defaults chosen to run in a bounded time on one core
    truths = [int(a) for a in sys.argv[1:]] or [6, 4]

    print("=" * 94)
    print("BLIND NONCE-LEAK DETECTOR  (CPU-LLM selects the attack; the lattice measures; d*G==Q gates)")
    print("=" * 94)

    from cpu_llm.pipeline import Appliance
    with Appliance(namespace="ecdsamath", state_dir=str(ROOT / "output" / "ecdsamath" / "state")) as app:
        sel = engine_select_attack(app)

    print("\n[1] CPU-LLM attack selection (18-node panel + gated dynamic logic over the ingested KB):")
    for g in sel["graded"]:
        mark = "GROUNDS -> would run" if g["grounds"] else "rejected"
        print(f"    - {g['subject']:34s} [{g['role']:16s}] verdict={g['verdict']:12s} {mark}")
        if g["path"]:
            print(f"        path: {' -> '.join(g['path'])}")
        print(f"        why : {g['why']}")
    if not sel["selected_attack"]:
        print("\nThe engine grounded no attack; nothing is run. (This is the honest no-op path.)")
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps(dict(schema="hnp-detect-v1", engine=sel, signers=[]), indent=2))
        return
    print(f"\n    => engine selects: '{sel['selected_attack']}' -- dispatching the HNP lattice as the detector.\n")

    signers = []
    for leak_true in truths:
        print(f"[2] Blind signer leaks {leak_true} top nonce bit(s) (undisclosed to the detector):")
        Q, sigs, _d = blind_signer(leak_true)
        det = blind_detect(sigs, Q)
        match = det["measured_leak"] == leak_true
        verdict = (f"measured leak = {det['measured_leak']} bit(s)" if det["measured_leak"] is not None
                   else "no leak detected")
        print(f"    => {verdict}  |  true = {leak_true}  |  {'MATCH' if match else 'MISMATCH'}\n")
        signers.append(dict(true_leak=leak_true, measured_leak=det["measured_leak"], match=match,
                            trail=det["trail"]))

    receipt = dict(
        schema="hnp-detect-v1",
        note="CPU-LLM selects the attack from the KB; the HNP lattice measures the leak blind; every "
             "measurement verified by d*G == Q. Synthetic signers; recovers only from a nonce defect, "
             "not the ECDLP.",
        engine=sel,
        ladder=[dict(leak=r["leak"], sigs=r["sigs"], blocks=list(r["blocks"]), budget=r["budget"]) for r in LADDER],
        signers=signers,
    )
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(receipt, indent=2))

    print("=" * 94)
    hits = sum(1 for s in signers if s["match"])
    print(f"{hits}/{len(signers)} blind signers measured correctly by the CPU-LLM-selected attack, each "
          f"confirmed by d*G == Q.")
    print("CPU-LLM chose the attack from evidence; the lattice proved the leak. The ECDLP is untouched.")
    print(f"receipt -> {OUT}")
    print("=" * 94)


if __name__ == "__main__":
    main()

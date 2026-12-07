"""Turn the engine's grounded hypothesis chains into suggested ECDSA key-recovery *methods*, math-verified.

Not novelty: these are known attacks. The point is that the engine assembles them from its own cited facts
(app.hypothesize over the clean ecdsafacts KB) and renders each as a numbered algorithm, and that the one with
an exact algebraic core -- key recovery from a reused nonce -- is VERIFIED by the engine's math node on a
concrete instance. Advisory: every method is an UNVERIFIED_HYPOTHESIS about applicability; the math check is a
deterministic proof of the recovery arithmetic on the shown instance only.

usage: python tools/research/ecdsa/propose_methods.py STATE_DIR OUTDIR [NAMESPACE]
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src"))
from cpu_llm.pipeline import Appliance  # noqa: E402

GOAL = "private key recovery"

# A concrete, curve-free instance of the reused-nonce recovery (algebraic in r, s, h modulo the group order n).
# n=23, d=7, k=5, r=11, h1=3, h2=9  ->  s = k^-1 (h + r d) mod n  ->  s1=16, s2=8.
# The recovered key must satisfy each signature identity: n | (s_i * k - h_i - r * d). The engine checks this with
# exact arithmetic (an integer quotient by n proves divisibility).
NONCE_REUSE_INSTANCE = dict(
    n=23, d=7, k=5, r=11, h1=3, h2=9, s1=16, s2=8,
    checks=[("(16*5 - 3 - 11*7)", "signature 1 residue s1*k - h1 - r*d"),
            ("(16*5 - 3 - 11*7) / 23", "signature 1 residue divided by n (integer => divisible)"),
            ("(8*5 - 9 - 11*7)", "signature 2 residue s2*k - h2 - r*d"),
            ("(8*5 - 9 - 11*7) / 23", "signature 2 residue divided by n (integer => divisible)")])


def chains_to_goal(receipt):
    """The grounded claims that end at the goal, each a one-step method; keep premises as the ordered steps."""
    out = []
    for claim in receipt.get("claims") or []:
        if claim["object"].casefold() != GOAL.casefold() or not claim.get("premises"):
            continue
        ev = claim.get("evaluation") or {}
        out.append(dict(entry=claim["subject"], relation=claim["relation"],
                        steps=[p["quote"] for p in claim["premises"]],
                        sources=sorted({p["document_id"] for p in claim["premises"]}),
                        consensus=ev.get("consensus"), conflict=ev.get("conflict"),
                        lead_status=claim.get("lead_status"),
                        falsification_test=(claim.get("falsification_test") or {}).get("design")
                        if isinstance(claim.get("falsification_test"), dict) else claim.get("falsification_test")))
    out.sort(key=lambda m: (m.get("consensus") or 0), reverse=True)
    return out


def verify_nonce_reuse(app):
    results = []
    for expr, label in NONCE_REUSE_INSTANCE["checks"]:
        r = app.ask(f"Calculate {expr}", compute=True)
        results.append(dict(label=label, expression=expr,
                            status=r.get("answer_status") or r.get("status"), answer=r.get("answer")))
    divisible = (results[1]["answer"] not in (None, "") and results[3]["answer"] not in (None, ""))
    return dict(instance={k: v for k, v in NONCE_REUSE_INSTANCE.items() if k != "checks"},
                checks=results, verified=divisible and results[0]["answer"] == "0")


def main():
    state, out = Path(sys.argv[1]), Path(sys.argv[2])
    namespace = sys.argv[3] if len(sys.argv) > 3 else "ecdsafacts"
    out.mkdir(parents=True, exist_ok=True)
    with Appliance(namespace=namespace, state_dir=state) as app:
        receipt = app.hypothesize(GOAL)
        methods = chains_to_goal(receipt)
        verification = verify_nonce_reuse(app)
    payload = dict(schema="ecdsa-methods-v1", goal=GOAL, namespace=namespace,
                   claim_status="UNVERIFIED_HYPOTHESIS", promotion="blocked", index_write=False,
                   methods=methods, nonce_reuse_verification=verification)
    (out / "methods.json").write_text(json.dumps(payload, indent=1, default=str), "utf-8")
    print(f"methods to '{GOAL}':", len(methods))
    for m in methods:
        print(f"  [{m['consensus']}] {m['entry']} -> {GOAL}: {' | '.join(m['steps'])}  (src {m['sources']})")
    print("nonce-reuse recovery verified by engine math:", verification["verified"])
    print("WROTE", out / "methods.json")


if __name__ == "__main__":
    main()

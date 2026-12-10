"""Dual-node verification of the ECDSA recovery math.

Uses BOTH deterministic nodes the engine provides:
  * math node  (app.ask(..., compute=True)) -- exact arithmetic: confirms the secp256k1 field prime and
    the numeric key-recovery residues on a concrete reused-nonce instance.
  * derive node (cpu_llm.derive_node.derive) -- symbolic identity proof: confirms the universal algebra
    that makes nonce reuse work (the private-key term cancels when two same-(k,r) signing equations are
    subtracted). The derive node proves identities only; it cannot "solve for d" (a conditional equation)
    and its parser collapses subscripts, so the numeric side is left to the math node.

usage: python tools/research/ecdsa/verify_math.py STATE_DIR NAMESPACE OUTDIR
"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src"))
from cpu_llm.pipeline import Appliance  # noqa: E402
from cpu_llm.derive_node import derive  # noqa: E402

P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F  # secp256k1 field prime

# math node: (label, request, expected-answer-string)
MATH_PROBES = [
    ("field prime p == 2^256 - 2^32 - 977", "Calculate 2**256 - 2**32 - 977", str(P)),
    ("reuse residual sig1  s1*k - h1 - r*d == 0 (toy n=23)", "Calculate (16*5 - 3 - 11*7)", "0"),
    ("reuse residual sig2  s2*k - h2 - r*d == -46 (toy n=23)", "Calculate (8*5 - 9 - 11*7)", "-46"),
    ("reuse residual sig2 / n integer => divisible", "Calculate (8*5 - 9 - 11*7) / 23", "-2"),
]

# derive node: (label, statement, expected-status). The crux identity uses single letters because the
# derive parser collapses subscripted names (h1->h); a,b stand for the two message hashes h1,h2.
DERIVE_PROBES = [
    ("private-key term cancels on subtraction (reuse crux)", "Show (a + r*d) - (b + r*d) = a - b", "derived"),
    ("regrouping the signing residue is an identity", "Show (s*k - h) - r*d = s*k - h - r*d", "derived"),
    ("conditional r*d = s*k - h is NOT a free identity (correctly refused)", "Show r*d = s*k - h", "refuted"),
]


def run_math(app):
    out = []
    for label, request, expected in MATH_PROBES:
        try:
            reply = app.ask(request, compute=True)
            math = reply.get("math") or {}
            answer = str(math.get("answer", ""))[:120]
            rec = dict(node="math", label=label, request=request, expected=expected,
                       status=reply.get("answer_status"), answer=answer,
                       method=(math.get("verification") or {}).get("method"),
                       matches=(answer.strip() == expected))
        except Exception as exc:  # noqa: BLE001
            rec = dict(node="math", label=label, request=request, expected=expected,
                       status="error", answer=str(exc)[:160], matches=False)
        out.append(rec)
    return out


def run_derive():
    out = []
    for label, statement, expected in DERIVE_PROBES:
        try:
            r = derive(statement)
            status = r.get("status")
            rec = dict(node="derive", label=label, statement=statement, expected_status=expected,
                       status=status, matches=(status == expected), reason=str(r.get("reason"))[:140])
        except Exception as exc:  # noqa: BLE001
            rec = dict(node="derive", label=label, statement=statement, expected_status=expected,
                       status="error", matches=False, reason=str(exc)[:160])
        out.append(rec)
    return out


def main():
    state, namespace, out = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
    out.mkdir(parents=True, exist_ok=True)
    with Appliance(namespace=namespace, state_dir=state) as app:
        math_results = run_math(app)
    derive_results = run_derive()
    probes = math_results + derive_results
    payload = dict(schema="ecdsa-dual-node-verification-v1", namespace=namespace,
                   claim_status="deterministic-check", nodes_used=["math", "derive"],
                   all_matched=all(p["matches"] for p in probes), probes=probes)
    (out / "math-verification.json").write_text(json.dumps(payload, indent=1, default=str), "utf-8")
    for p in probes:
        mark = "OK " if p["matches"] else "-- "
        extra = p.get("answer") or p.get("status")
        print(f"{mark}[{p['node']:>6}] {p['label']}: {extra}")
    print("all matched:", payload["all_matched"])
    print("WROTE", out / "math-verification.json")


if __name__ == "__main__":
    main()

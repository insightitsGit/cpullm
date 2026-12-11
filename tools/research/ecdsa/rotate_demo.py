"""Drive the bounded rotation controller over ECDSA recovery sub-problems and log every step.

usage: python tools/research/ecdsa/rotate_demo.py STATE_DIR NAMESPACE OUTDIR

Runs a representative mix (arithmetic, symbolic identity, relational claims) through
tools/research/rotation.py against the ECDSA KB, so each problem is settled by whichever node can --
math node, derive node, or the 18-node reason panel -- and rotates as a fallback when one hits a wall.
Writes rotation-trace.json and prints a readable per-step log. Advisory only (UNVERIFIED_HYPOTHESIS).
"""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools" / "research"))
from cpu_llm.pipeline import Appliance  # noqa: E402
import rotation as R  # noqa: E402


def _prem(doc, quote, s, rel, o):
    return [dict(document_id=doc, quote=quote, subject=s, relation=rel, object=o, start=0, end=len(quote))]


PROBLEMS = [
    {"kind": "arithmetic", "text": "2**256 - 2**32 - 977",
     "note": "secp256k1 field prime -> math node should settle"},
    {"kind": "identity", "text": "Show (a + r*d) - (b + r*d) = a - b",
     "note": "reuse crux: d cancels on subtraction -> derive node should settle (supported)"},
    {"kind": "identity", "text": "Show r*d = s*k - h",
     "note": "conditional, not a free identity -> derive should settle AGAINST (refuted)"},
    {"kind": "claim", "subject": "nonce reuse", "relation": "enables", "object": "private key recovery",
     "premises": _prem("ref:NguyenShparlinski2003-nonce#01", "Nonce reuse enables private key recovery.",
                       "nonce reuse", "enables", "private key recovery"),
     "note": "attack claim -> reason panel should support"},
    {"kind": "claim", "subject": "deterministic nonces", "relation": "enables", "object": "private key recovery",
     "premises": _prem("ref:RFC6979#04", "Deterministic nonces support ECDSA security.",
                       "deterministic nonces", "enables", "private key recovery"),
     "note": "defense mis-cast as attack -> panel should NOT support (against/inconclusive/wall)"},
    {"kind": "claim", "subject": "the hidden number problem", "relation": "enables",
     "object": "private key recovery",
     "premises": _prem("ref:BonehVenkatesan1996-hnp#02", "The hidden number problem enables private key recovery.",
                       "the hidden number problem", "enables", "private key recovery"),
     "note": "HNP claim -> panel should support"},
]


def main():
    state, namespace, out = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
    out.mkdir(parents=True, exist_ok=True)
    limits = R.RotationLimits(max_steps=8, allow_reframe_retry=True)
    results = []
    with Appliance(namespace=namespace, state_dir=state) as app:
        rows, _ = app.index.strict_source_rows(None)
        for p in PROBLEMS:
            res = R.run(p, app, limits=limits)
            res["note"] = p.get("note")
            results.append(res)
    payload = dict(schema="ecdsa-rotation-demo-v1", namespace=namespace, rows=len(rows),
                   claim_status="UNVERIFIED_HYPOTHESIS", promotion="blocked", index_write=False,
                   limits=dict(max_steps=limits.max_steps), results=results)
    (out / "rotation-trace.json").write_text(json.dumps(payload, indent=1, default=str), "utf-8")

    print(f"KB rows: {len(rows)}  |  max_steps per problem: {limits.max_steps}\n" + "=" * 92)
    for res in results:
        v = res["verdict"]
        head = f"[{res['problem'].get('kind')}] " + (res['problem'].get('text')
               or f"{res['problem'].get('subject')} -{res['problem'].get('relation')}-> {res['problem'].get('object')}")
        print(head)
        for st in res["trace"]:
            mark = "SETTLED" if st["settled"] else "wall   "
            extra = f" dir={st['direction']}" if st.get("direction") else ""
            nodes = f" nodes={st['applied_nodes']}" if st.get("applied_nodes") else ""
            print(f"    {st['index']}. {st['capability']:<20} -> {mark} [{st['status']}]{extra}"
                  f" {st.get('value') or ''}{nodes}  ({st['elapsed_ms']}ms)")
        if v["settled"]:
            print(f"    => SETTLED by {v['settled_by']} ({v['direction']}): {v['value']}")
        else:
            print(f"    => UNSETTLED: {v['wall']}")
        print("-" * 92)
    print("WROTE", out / "rotation-trace.json")


if __name__ == "__main__":
    main()

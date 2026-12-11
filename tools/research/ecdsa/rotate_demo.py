"""Drive the bounded rotation controller over ECDSA sub-problems, with the LLM helper as last resort.

usage: python tools/research/ecdsa/rotate_demo.py STATE_DIR NAMESPACE OUTDIR

Runs a mix (arithmetic, symbolic identity, relational claims, and one deliberately under-specified
question) through tools/research/rotation.py against the ECDSA KB. Deterministic nodes settle what they
can -- math, derive, the 18-node panel, and a grounded path_check over the KB relation graph. Only when ALL
of those wall does the LLM contributor (supplied here as `claude_llm_helper`) propose a reframing, which is
then re-verified deterministically. The LLM never produces the final verdict. Writes rotation-trace.json.
"""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools" / "research"))
sys.path.insert(0, str(HERE))
from cpu_llm.pipeline import Appliance  # noqa: E402
from cpu_llm.frontier import term_key  # noqa: E402
import rotation as R  # noqa: E402
import propose_methods as PM  # noqa: E402  (reuse build_edges / find_paths for the grounded path_check)


def _prem(doc, quote, s, rel, o):
    return [dict(document_id=doc, quote=quote, subject=s, relation=rel, object=o, start=0, end=len(quote))]


# ------------------------------------------------------------------ the LLM contributor (me)
def claude_llm_helper(request):
    """Advisory LLM contributor. Reframes a stuck sub-problem into a deterministically-checkable form.

    It returns {action, reframe, rationale} only; the controller re-verifies the reframe with a
    deterministic node and the LLM is never the final authority. Keyed on the stuck problem so the
    reasoning is explicit and auditable.
    """
    p = request.get("problem", {})
    text = (p.get("text") or "").lower()
    if "nonce" in text and ("reduce" in text or "safe" in text or "improve" in text or "measure" in text):
        return dict(
            action="reframe",
            reframe=dict(kind="claim", subject="deterministic nonces", relation="support",
                         object="ECDSA security"),
            rationale=("The question is under-specified for a calculator or an identity prover. The grounded, "
                       "checkable form of 'what most improves nonce safety' is the claim that deterministic "
                       "nonces (RFC 6979) support ECDSA security -- path_check can confirm that against the KB."))
    # default: do not fabricate; defer honestly
    return dict(action="give_up",
                rationale="No reframing into a deterministically-checkable form is warranted; leave UNSETTLED.")


PROBLEMS = [
    {"kind": "arithmetic", "text": "2**256 - 2**32 - 977",
     "note": "field prime -> math node settles"},
    {"kind": "identity", "text": "Show (a + r*d) - (b + r*d) = a - b",
     "note": "reuse crux -> derive settles (supported)"},
    {"kind": "identity", "text": "Show r*d = s*k - h",
     "note": "conditional -> derive settles AGAINST (refuted)"},
    {"kind": "claim", "subject": "nonce reuse", "relation": "enables", "object": "private key recovery",
     "premises": _prem("ref:NguyenShparlinski2003-nonce#01", "Nonce reuse enables private key recovery.",
                       "nonce reuse", "enables", "private key recovery"),
     "note": "panel walls (conflict) -> path_check settles supported (grounded path)"},
    {"kind": "claim", "subject": "deterministic nonces", "relation": "enables", "object": "private key recovery",
     "premises": _prem("ref:RFC6979#04", "Deterministic nonces support ECDSA security.",
                       "deterministic nonces", "enables", "private key recovery"),
     "note": "FALSE claim: panel walls -> path_check settles AGAINST (no attack path from this subject)"},
    {"kind": "claim", "subject": "the hidden number problem", "relation": "enables",
     "object": "private key recovery",
     "premises": _prem("ref:BonehVenkatesan1996-hnp#02", "The hidden number problem enables private key recovery.",
                       "the hidden number problem", "enables", "private key recovery"),
     "note": "panel walls -> path_check settles supported"},
    {"kind": "question", "text": "What single measure most improves ECDSA nonce safety?",
     "note": "walls every deterministic node -> LLM reframes -> path_check verifies"},
]


def main():
    state, namespace, out = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
    out.mkdir(parents=True, exist_ok=True)
    limits = R.RotationLimits(max_steps=8, max_llm_assists=1)
    results = []
    with Appliance(namespace=namespace, state_dir=state) as app:
        rows, _ = app.index.strict_source_rows(None)
        adj, label = PM.build_edges(rows)
        graph = dict(adj=adj, label=label, term_key=term_key, find_paths=PM.find_paths)
        context = dict(graph=graph)
        for p in PROBLEMS:
            res = R.run(p, app, context=context, llm_fn=claude_llm_helper, limits=limits)
            res["note"] = p.get("note")
            results.append(res)
    payload = dict(schema="ecdsa-rotation-demo-v2", namespace=namespace, rows=len(rows),
                   claim_status="UNVERIFIED_HYPOTHESIS", promotion="blocked", index_write=False,
                   limits=dict(max_steps=limits.max_steps, max_llm_assists=limits.max_llm_assists),
                   results=results)
    (out / "rotation-trace.json").write_text(json.dumps(payload, indent=1, default=str), "utf-8")

    print(f"KB rows: {len(rows)}  |  max_steps={limits.max_steps}  max_llm_assists={limits.max_llm_assists}\n"
          + "=" * 96)
    for res in results:
        v = res["verdict"]
        pr = res["problem"]
        head = f"[{pr.get('kind')}] " + (pr.get("text")
               or f"{pr.get('subject')} -{pr.get('relation')}-> {pr.get('object')}")
        print(head)
        for st in res["trace"]:
            mark = "SETTLED" if st["settled"] else "wall   "
            extra = f" dir={st['direction']}" if st.get("direction") else ""
            print(f"    {st['index']:>2}. {st['capability']:<22} -> {mark} [{st['status']}]{extra}"
                  f"  {str(st.get('value') or '')[:60]}  ({st['elapsed_ms']}ms)")
        if v["settled"]:
            tag = "  (LLM-assisted)" if v.get("assisted_by_llm") else ""
            print(f"    => SETTLED by {v['settled_by']} ({v['direction']}): {str(v['value'])[:70]}{tag}")
        else:
            print(f"    => UNSETTLED: {v['wall']}")
        print("-" * 96)
    print("WROTE", out / "rotation-trace.json")


if __name__ == "__main__":
    main()

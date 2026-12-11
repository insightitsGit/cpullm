"""Graph + fallback ladder: resolve claims over the GROWN graph through the full rotation.

usage: python tools/research/ecdsa/graph_rotation.py STATE_DIR NAMESPACE OUTDIR

Grows the KB graph (graph_reason.grow) and endorses its edges (graph_reason.endorse), then resolves a set
of claims with the bounded rotation controller (tools/research/rotation.py) whose path_check runs over the
GROWN closure (base edges + derived leads_to). The ladder is: 18-node panel -> path_check(grown graph) ->
derive -> math -> LLM reframe (fallback-of-the-fallback, re-verified). Well-formed graph claims settle
deterministically on the graph; an under-specified question falls through to the LLM, which reframes it into
a graph claim that path_check then verifies. Bounded + logged; advisory only (UNVERIFIED_HYPOTHESIS).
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
import propose_methods as PM  # noqa: E402
import graph_reason as G  # noqa: E402
import rotation as R  # noqa: E402

GOAL = "private key recovery"


def claude_llm_helper(request):
    """Advisory LLM contributor (me): reframe a stuck graph question into a graph claim. Re-verified below."""
    text = (request.get("problem", {}).get("text") or "").lower()
    if "nonce" in text and ("safe" in text or "improve" in text or "measure" in text or "reduce" in text):
        return dict(action="reframe",
                    reframe=dict(kind="claim", subject="deterministic nonces", relation="support",
                                 object="ECDSA security"),
                    rationale=("Under-specified for a calculator or identity prover; the grounded graph claim "
                               "is that deterministic nonces (RFC 6979) support ECDSA security -- path_check "
                               "can confirm that against the grown graph."))
    return dict(action="give_up", rationale="No graph-checkable reframing warranted; leave UNSETTLED.")


def main():
    state, namespace, out = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
    out.mkdir(parents=True, exist_ok=True)
    with Appliance(namespace=namespace, state_dir=state) as app:
        rows, _ = app.index.strict_source_rows(None)
        adj, label = PM.build_edges(rows)
        counter = PM.build_counter_edges(rows)
        grown = G.grow(adj, label, limits=G.GrowthLimits(max_rounds=6, max_inferences=400))
        endorsed = G.endorse(adj, label, grown["inferences"], counter_adj=counter)

        # grown graph for path_check: base edges + derived leads_to as direct edges
        grown_adj = {k: [dict(e) for e in v] for k, v in adj.items()}
        for inf in grown["inferences"]:
            if inf["relation"] == "leads_to":
                grown_adj.setdefault(inf["subject"], []).append(
                    dict(to=inf["object"], kind="leads_to", subject=label.get(inf["subject"], inf["subject"]),
                         object=label.get(inf["object"], inf["object"]), doc=None, quote=None))
        context = dict(graph=dict(adj=grown_adj, term_key=term_key, label=label))
        limits = R.RotationLimits(max_steps=8, max_llm_assists=1)

        # claims: a few grounded mechanisms + one false claim + one under-specified question
        goal_key = term_key(GOAL)
        mechanisms = [i for i in grown["inferences"] if i["relation"] == "leads_to" and i["object"] == goal_key]
        picks = sorted(mechanisms, key=lambda x: len(x["provenance"]), reverse=True)[:5]
        claims = [dict(kind="claim", subject=label.get(i["subject"], i["subject"]),
                       relation="leads_to", object=GOAL) for i in picks]
        claims.append(dict(kind="claim", subject="deterministic nonces", relation="enables",
                            object="private key recovery"))          # false -> path_check rejects
        claims.append(dict(kind="question", text="What single measure most improves ECDSA nonce safety?"))

        results = []
        for c in claims:
            results.append(R.run(c, app, context=context, llm_fn=claude_llm_helper, limits=limits))

    by_cap = {}
    for res in results:
        key = res["verdict"]["settled_by"] or "UNSETTLED"
        by_cap[key] = by_cap.get(key, 0) + 1
    payload = dict(schema="graph-rotation-v1", namespace=namespace, rows=len(rows),
                   claim_status="UNVERIFIED_HYPOTHESIS", promotion="blocked", index_write=False,
                   graph=dict(fact_nodes=grown["seed"]["fact_nodes"], inference_nodes=grown["totals"]["inference_nodes"],
                              endorsement_histogram=endorsed["mode_histogram"]),
                   settled_by=by_cap, results=results)
    (out / "graph-rotation.json").write_text(json.dumps(payload, indent=1, default=str), "utf-8")

    print(f"GROWN graph: {grown['seed']['fact_nodes']} facts -> {grown['totals']['inference_nodes']} inferences; "
          f"path_check runs over the grown closure")
    print(f"settled_by: {by_cap}\n" + "=" * 94)
    for res in results:
        pr = res["problem"]
        head = pr.get("text") or f"{pr.get('subject')} -{pr.get('relation')}-> {pr.get('object')}"
        print(f"[{pr.get('kind')}] {head}")
        for st in res["trace"]:
            mark = "SETTLED" if st["settled"] else "wall   "
            extra = f" dir={st['direction']}" if st.get("direction") else ""
            print(f"    {st['index']:>2}. {st['capability']:<22} -> {mark} [{st['status']}]{extra}  "
                  f"{str(st.get('value') or '')[:52]}")
        v = res["verdict"]
        if v["settled"]:
            tag = "  (LLM-assisted)" if v.get("assisted_by_llm") else ""
            print(f"    => {v['settled_by']} ({v['direction']}): {str(v['value'])[:60]}{tag}")
        else:
            print(f"    => UNSETTLED")
        print("-" * 94)
    print("WROTE", out / "graph-rotation.json")


if __name__ == "__main__":
    main()

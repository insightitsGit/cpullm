"""Grow the ECDSA/ECDLP KB graph by bounded inference and log every round.

usage: python tools/research/ecdsa/grow_graph.py STATE_DIR NAMESPACE OUTDIR

Seeds nodes/edges from the KB (propose_methods.build_edges), then runs the bounded growth engine
(tools/research/graph_reason.py) which derives transitive leads_to, convergent co_route, and dependency
depends_on relations, reifying each as a new inference node with provenance. Writes graph-growth.json and
prints a readable round-by-round summary with the inferences that terminate at private key recovery.
Advisory only (UNVERIFIED_HYPOTHESIS); nothing written to the KB index.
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

GOAL = "private key recovery"


def main():
    state, namespace, out = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
    out.mkdir(parents=True, exist_ok=True)
    with Appliance(namespace=namespace, state_dir=state) as app:
        rows, _ = app.index.strict_source_rows(None)
        adj, label = PM.build_edges(rows)
        counter = PM.build_counter_edges(rows)
    grown = G.grow(adj, label, limits=G.GrowthLimits(max_rounds=6, max_inferences=400))
    grown["namespace"] = namespace
    grown["rows"] = len(rows)
    endorsed = G.endorse(adj, label, grown["inferences"], counter_adj=counter)
    grown["endorsement"] = endorsed
    (out / "graph-growth.json").write_text(json.dumps(grown, indent=1, default=str), "utf-8")

    gk = term_key(GOAL)
    to_goal = [i for i in grown["inferences"] if i["relation"] == "leads_to" and i["object"] == gk]
    depends = [i for i in grown["inferences"] if i["relation"] == "depends_on"]
    co = [i for i in grown["inferences"] if i["relation"].startswith("co_route_to")]

    s = grown["seed"]; t = grown["totals"]
    print(f"SEED: {s['fact_nodes']} fact nodes, {s['base_edges']} base edges  (KB rows={len(rows)})")
    print(f"GROWN: {t['nodes']} nodes ({t['inference_nodes']} inferences), "
          f"{t['reachable_pairs']} reachable pairs, {t['rounds']} rounds, stopped={t['stopped']}")
    print("=" * 94)
    for r in grown["rounds"]:
        print(f"round {r['round']}: +{r['total_new']}  "
              f"(leads_to={r['new']['leads_to']}, co_route={r['new']['co_route']}, "
              f"depends_on={r['new']['depends_on']})  total_inferences={r['inference_nodes']}")
        for ex in r["examples"]:
            print(f"      e.g. {ex}")
    print("=" * 94)
    print(f"DERIVED mechanisms that reach {GOAL!r}: {len(to_goal)}")
    for i in sorted(to_goal, key=lambda x: len(x["provenance"]), reverse=True)[:12]:
        chain = " -> ".join([p["edge"].split(" -")[0] for p in i["provenance"]]
                            + [i["provenance"][-1]["edge"].split("-> ")[-1]])
        print(f"   [{len(i['provenance'])} hops] {chain}")
    print(f"\nDERIVED dependencies (depends_on): {len(depends)}"
          + ("  (this KB's extractor emits causal/structural kinds, not 'requires')" if not depends else ""))
    for i in depends[:10]:
        print(f"   {i['label']}")
    print(f"\nDERIVED alternative-route groupings (co_route): {len(co)}  (examples)")
    for i in co[:6]:
        print(f"   {i['label']}  — {i['note']}")

    e = grown["endorsement"]
    print("\n" + "=" * 94)
    print("MULTI-MODAL ENDORSEMENT — each edge backed by the reasoning KINDS that support it")
    print(f"  reasoning-mode histogram: {e['mode_histogram']}")
    print(f"  edges backed by >=3 modes: {e['multimodal']} / {len(e['items'])}   (max strength {e['max_strength']})")
    print("  strongest corroborated edges (mutually supporting modes):")
    for it in sorted(e["items"], key=lambda x: -x["strength"])[:8]:
        print(f"    [{it['strength']}] {it['subject']} -{it['relation']}-> {it['object']}  "
              f":: {', '.join(it['endorsed_by'])}")
    if e["contested"]:
        print(f"  contested by counter-evidence (argumentation withheld): {len(e['contested'])}  e.g.")
        for it in e["contested"][:4]:
            print(f"    - {it['subject']} -{it['relation']}-> {it['object']}  (chain touches an undermined node)")
    print("\nWROTE", out / "graph-growth.json")


if __name__ == "__main__":
    main()

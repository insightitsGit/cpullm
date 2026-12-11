"""Bounded graph-growth inference engine over a KB relation graph.

Seed a graph from KB facts (nodes) and the relations found in retrieval (edges). Then iterate: DERIVE new
relations, reify each as a new inference node carrying its provenance, and add the supported ones back so
later rounds can build on them. Three grounded rules (each new edge is justified by real edges, never a
speculative leap):

  R1 leads_to     transitive closure of forward edges        A->..->C  =>  (A, leads_to, C)
  R2 co_route     two distinct routes converge on a target   A~>X, B~>X =>  (A, co_route_to[X], B)
  R3 depends_on   a route meets a requirement                A~>C, C-requires->R  =>  (A, depends_on, R)

Bounds (no unbounded recursion): ``max_rounds`` and ``max_inferences``; growth also stops at a fixpoint.
Every round is logged. Nothing is promoted: each derived node is UNVERIFIED_HYPOTHESIS, provenance is kept
at every stage, and nothing is written to the KB index. This explicates what the KB already implies; it does
not invent facts and does not get closer to solving the ECDLP.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class GrowthLimits:
    max_rounds: int = 5
    max_inferences: int = 400          # hard ceiling on derived nodes (bounds the closure)
    max_new_per_round: int = 200
    max_co_route: int = 60             # co_route is O(n^2); cap it so it cannot starve the useful rules
    min_routes_for_co: int = 3         # only flag convergence when >= this many distinct routes reach a target


def seed(adj, label):
    """Base graph from KB forward edges. Returns (nodes, base_edges)."""
    nodes = {k: dict(label=v, kind="fact") for k, v in label.items()}
    base = []
    for sk, edges in adj.items():
        for e in edges:
            base.append(dict(src=sk, dst=e["to"], kind=e["kind"], derived=False,
                             citation=dict(document_id=e.get("doc"), quote=e.get("quote"))))
    return nodes, base


def grow(adj, label, *, limits=None):
    limits = limits or GrowthLimits()
    nodes, base = seed(adj, label)
    base_by_src = {}
    for e in base:
        base_by_src.setdefault(e["src"], []).append(e)

    # reach[(a,c)] = provenance path (list of base-edge refs). Seed with 1-hop base edges.
    reach = {}
    for e in base:
        reach.setdefault((e["src"], e["dst"]), [e])

    inferences = []          # reified inference nodes
    seen_infer = set()       # dedupe keys
    rounds = []
    co_total = 0             # co_route is capped across all rounds

    def add_inference(subject, relation, obj, provenance, rnd, note=None):
        key = (subject, relation, obj)
        if key in seen_infer or len(inferences) >= limits.max_inferences:
            return False
        seen_infer.add(key)
        lab = f"{label.get(subject, subject)}  -{relation}->  {label.get(obj, obj)}"
        node_key = ("infer",) + key
        nodes[node_key] = dict(label=lab, kind="inference", relation=relation,
                               subject=subject, object=obj, round=rnd, note=note)
        inferences.append(dict(subject=subject, relation=relation, object=obj, label=lab, round=rnd,
                               provenance=provenance, note=note,
                               claim_status="UNVERIFIED_HYPOTHESIS"))
        return True

    for rnd in range(1, limits.max_rounds + 1):
        new_this_round = {"leads_to": 0, "co_route": 0, "depends_on": 0}
        examples = []

        # ---- R1: extend reachability by one hop, reify multi-hop paths as leads_to inferences ----
        additions = []
        for (a, b), path in list(reach.items()):
            for e in base_by_src.get(b, []):
                c = e["dst"]
                if a == c:
                    continue
                if (a, c) in reach:
                    continue
                newpath = path + [e]
                additions.append(((a, c), newpath))
        for (a, c), newpath in additions:
            if (a, c) in reach:
                continue
            if sum(new_this_round.values()) >= limits.max_new_per_round:
                break
            reach[(a, c)] = newpath
            if len(newpath) >= 2:  # multi-hop => a genuine new relation
                if add_inference(a, "leads_to", c, _prov(newpath, label), rnd):
                    new_this_round["leads_to"] += 1
                    if len(examples) < 4:
                        examples.append(nodes[("infer", a, "leads_to", c)]["label"])

        # ---- R3: dependency closure (a route meets a requirement) -- runs before co_route so it is not starved
        for (a, c), path in list(reach.items()):
            for e in base_by_src.get(c, []):
                if e["kind"] != "requires":
                    continue
                r = e["dst"]
                if a == r:
                    continue
                if add_inference(a, "depends_on", r, _prov(path + [e], label), rnd,
                                 note="route meets a requirement"):
                    new_this_round["depends_on"] += 1

        # ---- R2: convergent alternative routes to a target (capped; only real convergence) ----
        targets = {}
        for (a, c) in reach:
            targets.setdefault(c, []).append(a)
        for x, srcs in sorted(targets.items(), key=lambda kv: -len(set(kv[1]))):
            srcs = sorted(set(srcs))
            if len(srcs) < limits.min_routes_for_co:
                continue
            for i in range(len(srcs)):
                for j in range(i + 1, len(srcs)):
                    if co_total >= limits.max_co_route:
                        break
                    a, b = srcs[i], srcs[j]
                    if (a, b) in reach or (b, a) in reach:   # not alternatives if one leads to the other
                        continue
                    rel = f"co_route_to[{label.get(x, x)}]"
                    if add_inference(a, rel, b, _prov(reach[(a, x)] + reach[(b, x)], label), rnd,
                                     note=f"alternative routes converging on {label.get(x, x)!r}"):
                        new_this_round["co_route"] += 1
                        co_total += 1

        total_new = sum(new_this_round.values())
        rounds.append(dict(round=rnd, new=new_this_round, total_new=total_new,
                           inference_nodes=len(inferences), examples=examples))
        if total_new == 0 or len(inferences) >= limits.max_inferences:
            break

    fact_nodes = sum(1 for n in nodes.values() if n["kind"] == "fact")
    return dict(
        schema="graph-growth-v1", claim_status="UNVERIFIED_HYPOTHESIS", promotion="blocked", index_write=False,
        seed=dict(fact_nodes=fact_nodes, base_edges=len(base)),
        totals=dict(nodes=len(nodes), inference_nodes=len(inferences),
                    reachable_pairs=len(reach), rounds=len(rounds),
                    stopped=("fixpoint" if rounds and rounds[-1]["total_new"] == 0 else "budget")),
        rounds=rounds, inferences=inferences,
    )


def _prov(path, label):
    """A readable, citation-preserving provenance trail for a derived edge."""
    steps = []
    for e in path:
        steps.append(dict(edge=f"{label.get(e['src'], e['src'])} -{e['kind']}-> {label.get(e['dst'], e['dst'])}",
                          document_id=(e.get("citation") or {}).get("document_id"),
                          quote=(e.get("citation") or {}).get("quote")))
    return steps

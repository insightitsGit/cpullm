"""Ground the 18-node panel with claim-scoped supporting AND opposing evidence from the KB graph.

Problem it fixes: called with one affirming premise and no snapshot rows, app.reason_about returns a
near-constant 'conflict' for every relational claim (the panel judges the FORM of "X enables Y", and its
built-in opposing() only matches a direct same-endpoint opposite-sign edge, which these claims never have).
So the 18 nodes never discriminate a true attack claim from a false defense claim.

Grounding (KB-agnostic): for a claim (subject -> object),
  * reconstruct the real forward chain subject -> ... -> object and feed it as a multi-link candidate with a
    per-hop supporting premise (so the support nodes see true coverage), and
  * collect OPPOSING evidence from the KB -- preventive edges out of the subject (undermines/decreases/
    constrains) and edges where the subject supports the defense of the goal -- and pass it in, so the
    argumentation and nonmonotonic nodes actually attack/defeat the claim.
Then read a polarity-aware verdict. Advisory only (UNVERIFIED_HYPOTHESIS); nothing promoted.
"""
from __future__ import annotations

from collections import deque

SUPPORT_FAMILY = ("fuzzy", "compositional", "possibilistic", "probabilistic",
                  "inductive", "evidential", "causal", "deductive")
DEFENSE_HINTS = ("security", "safety", "protection")


def reconstruct_path(adj, sk, ok, max_depth=8):
    """Shortest forward chain sk -> ok as a list of hop-edge dicts, or None."""
    seen, parent = {sk}, {}
    dq = deque([sk])
    while dq:
        cur = dq.popleft()
        if cur == ok:
            break
        for e in adj.get(cur, []):
            nk = e["to"]
            if nk not in seen:
                seen.add(nk)
                parent[nk] = (cur, e)
                dq.append(nk)
    if ok not in parent and sk != ok:
        return None
    hops, node = [], ok
    while node != sk:
        cur, e = parent[node]
        hops.append(e)
        node = cur
    return list(reversed(hops))


def opposing_evidence(sk, ok, adj, counter_adj, label):
    """Opposing evidence for (subject -> object): preventive edges out of subject, and subject-supports-defense."""
    out = []
    for e in counter_adj.get(sk, []):
        out.append(dict(reason="preventive edge from subject", kind=e["kind"],
                        edge=f"{label.get(sk, sk)} -{e['kind']}-> {label.get(e['to'], e['to'])}",
                        document_id=e.get("doc"), quote=e.get("quote")))
    for e in adj.get(sk, []):
        lbl = (label.get(e["to"], e["to"]) or "").lower()
        if any(h in lbl for h in DEFENSE_HINTS) and e["kind"] == "supports":
            out.append(dict(reason="subject supports the defense of the goal", kind=e["kind"],
                            edge=f"{label.get(sk, sk)} -supports-> {label.get(e['to'], e['to'])}",
                            document_id=e.get("doc"), quote=e.get("quote")))
    return out


def grounded_panel(subject, relation, object, adj, counter_adj, label, rows, *, encode=None):
    from cpu_llm.compound.discovery.candidates import Candidate, key, _premises as build_premises
    from cpu_llm.compound.discovery.synthesis import RelationIndex
    from cpu_llm.compound.discovery.reasoning_panel import reasoning_panel

    sk, ok = key(subject), key(object)
    path = reconstruct_path(adj, sk, ok)
    via, premises = [], []
    if path:
        for e in path[:-1]:
            via.append(label.get(e["to"], e["to"]))
        for e in path:
            q = e.get("quote") or ""
            premises.append(dict(document_id=e.get("doc") or "kb", quote=q,
                                 subject=label.get(e.get("subject") and key(e["subject"]) or "", e.get("subject", "")),
                                 relation=e["kind"], object=label.get(e["to"], e["to"]),
                                 start=0, end=len(q)))
    opposing = opposing_evidence(sk, ok, adj, counter_adj, label)

    cand = Candidate(subjects=(subject,), predicate=str(relation or "enables"), object=str(object),
                     via=tuple(via), pattern="chain",
                     text=f"{subject} {relation} {object}", producer="grounded_panel",
                     premises=build_premises(premises))
    index = RelationIndex.build(list(rows or []))
    panel = reasoning_panel(cand, index, encode=encode, opposing=opposing)

    vals = {n["node"]: n.get("value") for n in panel.get("nodes", []) if n.get("status") == "applied"}
    support = [vals[n] for n in SUPPORT_FAMILY if vals.get(n) is not None]
    support_mean = round(sum(support) / len(support), 4) if support else None
    arg = vals.get("argumentation")
    nonmono = vals.get("nonmonotonic")

    # chain-aware opposition: nodes ON the path (beyond the entry) that a KB defense undermines. This is
    # distinct from `opposing` (which negates the entry node); a contested chain is still executable when
    # its precondition holds, but a known mitigation exists against it.
    defended = {e["to"] for edges in counter_adj.values() for e in edges}
    contested = []
    if path:
        for lbl in via:   # only mechanism steps between entry and goal; the goal itself is excluded
            if key(lbl) in defended and lbl not in contested:
                contested.append(lbl)

    path_found = path is not None
    if not path_found:
        verdict, why = "against", "no grounded mechanism path in KB"
    elif opposing:
        verdict, why = "against", f"attacked by {len(opposing)} opposing edge(s); defense dominates"
    elif support_mean is not None and support_mean >= 0.60 and (arg in (None, 1.0)):
        verdict, why = "supported", "grounded chain, no opposing evidence, support family high"
    else:
        verdict, why = "inconclusive", "grounded but support not decisive"

    return dict(
        schema="grounded-panel-v1", claim_status="UNVERIFIED_HYPOTHESIS",
        subject=subject, relation=relation, object=object, verdict=verdict, why=why,
        path=[label.get(sk, sk)] + via + [label.get(ok, ok)] if path_found else None,
        opposing=opposing, contested=contested, support_mean=support_mean, argumentation=arg, nonmonotonic=nonmono,
        panel_consensus=panel.get("consensus"), panel_conflict=panel.get("conflict"),
        coverage=panel.get("coverage"), node_values=vals,
    )


def grounded_verdict(subject, relation, object, adj, counter_adj, label, rows, *, encode=None):
    """One call that grounds the panel AND runs the gated dynamic-logic combination. This is the integration
    surface: any caller (the guess engine, a rotation capability) gets a single conflict-free verdict
    (supported / contested / against / inconclusive) with the supporting chain, the opposing/contesting
    evidence, and the per-node readings. Advisory; UNVERIFIED_HYPOTHESIS."""
    from dynamic_logic import combine_dynamic

    gp = grounded_panel(subject, relation, object, adj, counter_adj, label, rows, encode=encode)
    combo = combine_dynamic(gp["node_values"], chain_present=(gp["path"] is not None),
                            contested=bool(gp.get("contested")))
    return dict(
        schema="grounded-verdict-v1", claim_status="UNVERIFIED_HYPOTHESIS",
        subject=subject, relation=relation, object=object,
        verdict=combo["verdict"], why=combo["why"], conflict=combo["conflict"],
        order=combo["order"], gate=combo["gate"], support=combo["support"],
        opposing=gp["opposing"], contested=gp.get("contested", []), path=gp["path"],
        node_values=gp["node_values"], trace=combo["trace"],
    )

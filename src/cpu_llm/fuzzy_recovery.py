"""Advisory fuzzy-logic / generic-conceptual recovery for insufficient discovery results.

When Frontier returns ``insufficient_evidence`` or a shortage, its exact term scoping has dropped
every relation edge whose terms do not lexically share a focus word with the topic. This module is a
*separate, advisory* recovery pass. It does not touch the deterministic pipeline, it writes nothing to
the index, and it promotes nothing: every lead it returns is an ``UNVERIFIED_HYPOTHESIS`` carrying a
graded confidence and the source spans it was built from.

Two techniques, as named by the request:

* **generic conceptual** — the topic is matched to graph terms by encoder cosine, not by shared words,
  so a conceptually near term ("cycle" ~ "periodic orbit") enters the neighbourhood even when no word
  is shared. This is the conceptual generalisation the exact head-noun scoping cannot do.
* **fuzzy logic** — each conceptual match is a degree of membership, not a yes/no. Membership is a
  linear ramp above a floor, and a chain's confidence is the fuzzy-AND (product or minimum t-norm) of
  its memberships and edge weights. Nothing crosses into "verified": the deterministic result stands.

The pass is deterministic given the snapshot and the encoder.
"""
from __future__ import annotations

from dataclasses import dataclass

from cpu_llm.frontier import Budget, FrontierLimits, build_graph, distinctive, term_head, topic_focus

CLAIM_STATUS = "UNVERIFIED_HYPOTHESIS"
SCHEMA = "fuzzy-conceptual-recovery-v1"
DEFAULT_THETA = 0.55          # cosine floor: below it, a term is not conceptually in the neighbourhood
DEFAULT_REPORT = 0.30         # advisory leads below this membership are not reported
HEDGED_WEIGHT = 0.6           # a hedged edge contributes less to the fuzzy-AND than a plain one


def membership(cosine: float, theta: float = DEFAULT_THETA) -> float:
    """Linear fuzzy membership of 'conceptually related to the topic': 0 at ``theta``, 1 at 1.0."""
    if cosine <= theta:
        return 0.0
    if cosine >= 1.0:
        return 1.0
    return (cosine - theta) / (1.0 - theta)


def _tnorm(values, kind: str) -> float:
    """Fuzzy-AND of membership degrees. 'product' multiplies; 'minimum' takes the weakest link."""
    out = 1.0
    if kind == "minimum":
        return min(values, default=0.0)
    for value in values:
        out *= value
    return out


@dataclass
class ConceptLead:
    text: str
    confidence: float
    membership: float
    anchor: str
    relation: str
    endpoint: str
    hops: int
    evidence: list

    def public(self) -> dict:
        return dict(schema=SCHEMA, claim_status=CLAIM_STATUS, promotion="blocked", index_write=False,
                    text=self.text, confidence=round(self.confidence, 4), membership=round(self.membership, 4),
                    anchor=self.anchor, relation=self.relation, endpoint=self.endpoint, hops=self.hops,
                    evidence=self.evidence)


def _topic_vector(encode, topic, graph, budget):
    from cpu_llm.frontier import _unit_vectors
    stems, present, focus = topic_focus(topic, graph)
    distinct = distinctive(focus or present or stems)
    phrase = " ".join(distinct) if distinct else topic
    return _unit_vectors(encode, [phrase], budget)[phrase], focus or present or stems


def _edge_evidence(edge):
    return [dict(document_id=proof["document_id"], quote=proof["quote"],
                 start=proof.get("start"), end=proof.get("end"))
            for proof in edge.proofs]


def fuzzy_conceptual_recovery(topic, rows, encode, *, theta=DEFAULT_THETA, report_floor=DEFAULT_REPORT,
                              top_concepts=40, max_leads=10, tnorm="product", limits=None):
    """Return advisory graded leads for one topic. ``encode(texts)`` returns one vector per text.

    The deterministic result is computed elsewhere and never changed here. With ``encode=None`` the pass
    is skipped and the receipt says so, so a CPU-only caller keeps working.
    """
    import numpy as np

    from cpu_llm.frontier import _unit_vectors
    receipt = dict(schema=SCHEMA, topic=topic, claim_status=CLAIM_STATUS, promotion="blocked",
                   index_write=False, theta=theta, tnorm=tnorm, leads=[])
    if encode is None:
        return {**receipt, "status": "skipped", "reason": "no_encoder", "neighbourhood": []}
    limits = limits or FrontierLimits()
    budget = Budget(limits, clock=__import__("time").monotonic)
    budget.counters = dict(rounds=0, candidates=0, edges=0, bytes=0)
    graph = build_graph(rows, budget)
    if not graph.edges:
        return {**receipt, "status": "no_edges", "neighbourhood": []}

    # Surfaces in the graph, each keyed by its canonical term key.
    surfaces, key_of = {}, {}
    for edge in graph.edges.values():
        for key, surface in ((edge.subject_key, edge.subject), (edge.object_key, edge.object)):
            surfaces.setdefault(key, surface)
            key_of[surface] = key
    try:
        topic_vec, focus = _topic_vector(encode, topic, graph, budget)
        term_vecs = _unit_vectors(encode, sorted(surfaces.values()), budget)
    except (ValueError, RuntimeError, OSError) as error:
        return {**receipt, "status": "encode_failed", "reason": type(error).__name__, "neighbourhood": []}

    # generic conceptual: rank graph terms by cosine to the topic; keep those above the floor.
    focus_set = set(focus)
    scored = []
    for key, surface in surfaces.items():
        cos = float(np.asarray(topic_vec) @ np.asarray(term_vecs[surface]))
        mu = membership(cos, theta)
        # A term that already shares a focus word is handled by exact Frontier; this pass is for the rest.
        lexical = bool(focus_set & (set(key.split())))
        if mu > 0 and not lexical:
            scored.append((key, surface, cos, mu))
    scored.sort(key=lambda item: item[3], reverse=True)
    neighbourhood = scored[:top_concepts]
    receipt["neighbourhood"] = [dict(term=surface, cosine=round(cos, 4), membership=round(mu, 4))
                                for _, surface, cos, mu in neighbourhood[:top_concepts]]
    near = {key: mu for key, _, _, mu in neighbourhood}

    # Edges touching a conceptual neighbour become advisory leads, graded by the fuzzy-AND.
    leads = []
    for edge in graph.edges.values():
        weight = HEDGED_WEIGHT if edge.hedged else 1.0
        for anchor_key, other_key, other_surface in ((edge.subject_key, edge.object_key, edge.object),
                                                      (edge.object_key, edge.subject_key, edge.subject)):
            mu = near.get(anchor_key)
            if mu is None:
                continue
            confidence = _tnorm([mu, weight], tnorm)
            if confidence < report_floor:
                continue
            anchor_surface = surfaces[anchor_key]
            verb = edge.kind.replace("_", " ")
            text = (f"{topic} is conceptually close to “{anchor_surface}” "
                    f"(membership {mu:.2f}); that term {verb} “{other_surface}” in the sources.")
            leads.append(ConceptLead(text=text, confidence=confidence, membership=mu, anchor=anchor_surface,
                                     relation=edge.kind, endpoint=other_surface, hops=1,
                                     evidence=_edge_evidence(edge)))
            break
    leads.sort(key=lambda lead: lead.confidence, reverse=True)
    deduped, seen = [], set()
    for lead in leads:
        signature = (lead.anchor, lead.relation, lead.endpoint)
        if signature in seen:
            continue
        seen.add(signature)
        deduped.append(lead)
    receipt["leads"] = [lead.public() for lead in deduped[:max_leads]]
    receipt["status"] = "advisory_leads" if receipt["leads"] else "no_conceptual_leads"
    receipt["neighbourhood_size"] = len(neighbourhood)
    receipt["edges_considered"] = len(graph.edges)
    return receipt

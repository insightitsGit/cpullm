"""Reasoning-node recovery for the cases where Frontier finds nothing on the topic, and for invention.

When Frontier returns ``insufficient_evidence`` (its exact relation scoping reached no surviving lead) or an
invention request needs seeds, this pass reaches for conceptually related evidence with the reasoning nodes and
returns advisory leads. It builds on the fuzzy generic-conceptual reach and then scores each lead with an
ensemble of nodes:

* **fuzzy** — membership of the anchor term in the topic's conceptual neighbourhood (the base reach);
* **inductive** — how many independent sources carry the lead's relation (Laplace rule of succession);
* **evidential** — Dempster-Shafer combination of the fuzzy and inductive masses into one belief;
* **abductive** — endpoints that several leads converge on are ranked as competing explanations.

It is advisory, exactly like the fuzzy pass: it never changes a deterministic answer, writes nothing to the
index, and every lead is ``UNVERIFIED_HYPOTHESIS`` with its source spans. With no encoder it reports a skip, so
CPU-only callers keep working.
"""
from __future__ import annotations

from collections import defaultdict

from cpu_llm.fuzzy_recovery import DEFAULT_THETA, fuzzy_conceptual_recovery
from cpu_llm.reasoning import get

DEFAULT_NODES = ("fuzzy", "inductive", "evidential", "abductive")
SCHEMA = "reasoning-recovery-v1"


def dense_encoder(pipeline):
    """Wrap ``pipeline.encode_texts`` to return only the dense core ``[16:384]``.

    The pipeline tensor's first 16 dims are a non-semantic header whose magnitude swamps cosine, so every
    conceptual comparison must use the dense core. See ``docs/research/open-problems-frontier/REPORT.md``.
    """
    import numpy as np
    from vectorprism.tensor_contract import PSMTensorContract as C

    raw = pipeline.encode_texts

    def encode(texts):
        vectors = np.asarray(raw(list(texts)), dtype=float)
        return vectors[:, C.DENSE_CORE.start:C.DENSE_CORE.end]

    return encode


def reasoning_recovery(topic, rows, encode, *, nodes=DEFAULT_NODES, theta: float = DEFAULT_THETA,
                       max_leads: int = 10):
    """Advisory leads for a topic Frontier could not resolve, scored by the reasoning-node ensemble."""
    receipt = dict(schema=SCHEMA, topic=topic, claim_status="UNVERIFIED_HYPOTHESIS", promotion="blocked",
                   index_write=False, nodes_used=list(nodes), leads=[])
    base = fuzzy_conceptual_recovery(topic, rows, encode, theta=theta, max_leads=max_leads * 3)
    if base.get("status") != "advisory_leads":
        return {**receipt, "status": base.get("status", "no_conceptual_leads"),
                "reason": base.get("reason"), "neighbourhood": base.get("neighbourhood", [])}

    inductive, evidential, abductive = get("inductive"), get("evidential"), get("abductive")
    leads = base["leads"]

    # Each lead's conceptual membership (fuzzy) is combined with how many distinct sources carry it (inductive)
    # into one Dempster-Shafer belief (evidential).
    for lead in leads:
        sources = len({ev["document_id"] for ev in lead.get("evidence", []) if ev.get("document_id")})
        support = inductive.decide(supporting=sources, total=sources + 1).value if sources else 0.0
        mu = float(lead["membership"])
        masses = [
            {("relevant",): mu, ("relevant", "off"): 1.0 - mu},
            {("relevant",): support, ("relevant", "off"): 1.0 - support},
        ]
        belief = evidential.decide(masses=masses, query=["relevant"]).value
        lead["ensemble"] = dict(fuzzy_membership=round(mu, 4), sources=sources,
                                inductive_support=round(support, 4), evidential_belief=round(belief, 4))

    # Endpoints several leads converge on are competing explanations; rank them by coverage (abductive).
    by_endpoint = defaultdict(list)
    for lead in leads:
        by_endpoint[lead["endpoint"]].append(lead)
    converging = {k: v for k, v in by_endpoint.items() if len(v) > 1}
    if converging:
        total = sum(len(v) for v in converging.values())
        hypotheses = [dict(name=endpoint, prior=0.5, coverage=len(v) / total) for endpoint, v in converging.items()]
        ranking = abductive.decide(hypotheses=hypotheses).detail["ranking"]
        receipt["convergent_endpoints"] = ranking

    leads.sort(key=lambda lead: lead["ensemble"]["evidential_belief"], reverse=True)
    receipt["leads"] = leads[:max_leads]
    receipt["status"] = "advisory_leads"
    receipt["neighbourhood"] = base.get("neighbourhood", [])[:max_leads]
    return receipt

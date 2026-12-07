"""One call that brings every generator, the eighteen reasoning nodes, and the math checker to one topic.

This adds no new reasoning. It *composes* routes that already exist:

* **Frontier** (screened) and **conceptual_frontier** generate candidate relation claims with exact premises;
* each distinct claim is evaluated by the eighteen-node panel (``reason_about``), grouped by reasoning family;
* any claim the engine's own math detector recognises as a math problem is checked by the math/derive node;
* claims are ranked so that *grounded* (premise-backed) and *cross-corroborated* (found by both generators)
  candidates with a ready falsification test rise to the top.

Advisory throughout: every claim is ``UNVERIFIED_HYPOTHESIS`` with ``promotion="blocked"`` and
``index_write=False``; the math checker only *verifies* a quantitative sub-claim deterministically, it never
invents one; nothing is promoted or written to any index.
"""
from __future__ import annotations

from typing import Any
from uuid import uuid4

SCHEMA = "hypothesize-v1"


def _premises(subject: str, relation: str, obj: str, items) -> list[dict[str, Any]]:
    """Normalise Frontier citations / conceptual-frontier evidence into reason_about premises."""
    out: list[dict[str, Any]] = []
    for item in items or []:
        if not isinstance(item, dict):
            continue
        doc = item.get("document_id") or item.get("document") or item.get("source")
        if not doc:
            continue
        quote = item.get("quote") or item.get("span") or item.get("chunk_text") or ""
        try:
            start, end = int(item.get("start", 0)), int(item.get("end", len(quote)))
        except (TypeError, ValueError):
            start, end = 0, len(quote)
        out.append(dict(document_id=doc, quote=quote, subject=subject, relation=relation, object=obj,
                        start=start, end=end))
    return out


def _key(subject, relation, obj):
    return (str(subject).casefold().strip(), str(relation), str(obj).casefold().strip())


def _conceptual_claims(app, topic):
    result = app.conceptual_frontier(topic)
    claims = []
    for cand in result.get("candidates") or []:
        subject, relation, obj = cand.get("subject"), cand.get("relation"), cand.get("object")
        if not (subject and obj):
            continue
        relation = relation or "affects"
        claims.append(dict(subject=subject, relation=relation, object=obj,
                           text=cand.get("question") or f"{subject} {relation} {obj}",
                           premises=_premises(subject, relation, obj, cand.get("evidence")),
                           counterevidence=list(cand.get("counterevidence") or []),
                           route="conceptual_frontier", lead_status=None, falsification_test=None, novelty=None,
                           reasoning=None))
    receipt = dict(status=result.get("status"), stop_reason=result.get("stop_reason"),
                   target_concept=result.get("target_concept"), returned=len(claims))
    return claims, receipt


def _frontier_claims(app, topic, session):
    reply = app.ask(f"Frontier: {topic}.", frontier={"screen": True}, session_id=session)
    front = reply.get("frontier") or {}
    claims = []
    for hyp in front.get("hypotheses") or []:
        anchors = hyp.get("anchors") or []
        subject = hyp.get("subject") or (anchors[0] if anchors else None)
        obj = hyp.get("object") or (anchors[-1] if len(anchors) > 1 else None)
        if not (subject and obj):
            continue
        relation = hyp.get("relation") or "affects"
        check = hyp.get("check") or {}
        claims.append(dict(subject=subject, relation=relation, object=obj,
                           text=hyp.get("text") or f"{subject} {relation} {obj}",
                           premises=_premises(subject, relation, obj, hyp.get("citations")),
                           counterevidence=[], route="frontier",
                           lead_status=check.get("lead_status") or hyp.get("lead_status"),
                           falsification_test=hyp.get("falsification_test"),
                           novelty=(hyp.get("scores") or {}).get("novelty"),
                           reasoning=hyp.get("reasoning")))
    receipt = dict(status=front.get("status"), returned=len(front.get("hypotheses") or []),
                   shortage=front.get("shortage"))
    return claims, receipt


def _merge(*groups):
    merged: dict[tuple, dict] = {}
    for claims in groups:
        for claim in claims:
            key = _key(claim["subject"], claim["relation"], claim["object"])
            if key in merged:
                keep = merged[key]
                keep["routes"] = sorted(set(keep["routes"]) | {claim["route"]})
                if len(claim.get("premises") or []) > len(keep.get("premises") or []):
                    keep["premises"] = claim["premises"]
                keep["lead_status"] = keep.get("lead_status") or claim.get("lead_status")
                keep["falsification_test"] = keep.get("falsification_test") or claim.get("falsification_test")
                keep["counterevidence"] = keep.get("counterevidence") or claim.get("counterevidence")
                keep["novelty"] = keep.get("novelty") if keep.get("novelty") is not None else claim.get("novelty")
                if claim.get("reasoning") and not keep.get("reasoning"):
                    keep["reasoning"] = claim["reasoning"]
            else:
                claim = dict(claim)
                claim["routes"] = [claim.pop("route")]
                merged[key] = claim
    return list(merged.values())


def _math_check(app, text):
    from cpu_llm.math_node import execute_math, math_seed
    try:
        target = math_seed(text, forced=False)
    except Exception:  # detector must never break the pass
        target = None
    if not target:
        return dict(status="not_applicable")
    try:
        res = execute_math(app, text, target[0])
    except Exception as exc:
        return dict(status="error", reason=type(exc).__name__)
    verification = (res.get("math") or {}).get("verification") or {}
    return dict(status=res.get("answer_status") or res.get("status"),
                answer=res.get("answer"), method=verification.get("method"))


def _evaluate(app, claim):
    """Eighteen-node family read for one claim. Reuse an attached Frontier panel; else run reason_about."""
    panel = claim.get("reasoning")
    if not (isinstance(panel, dict) and "by_family" in panel):
        panel = app.reason_about(claim["subject"], claim["relation"], claim["object"],
                                 premises=claim.get("premises") or [])
    families = panel.get("by_family") or {}
    support = panel.get("support") or {}
    return dict(consensus=panel.get("consensus"), conflict=panel.get("conflict"),
                applied=panel.get("applied"), coverage=panel.get("coverage"), by_family=families,
                high=list(support.get("high") or []), low=list(support.get("low") or []),
                rationale=panel.get("rationale"))


def _score(claim):
    evaluation = claim["evaluation"]
    grounded = 1.0 if claim.get("premises") else 0.0
    corroborated = 1.0 if len(claim.get("routes") or []) > 1 else 0.0
    testable = 1.0 if (claim.get("lead_status") == "testable" or claim.get("falsification_test")) else 0.0
    consensus = evaluation.get("consensus") or 0.0
    coverage = evaluation.get("coverage") or 0.0
    disputed = 1.0 if claim.get("counterevidence") else 0.0
    math_ok = 1.0 if (claim.get("math") or {}).get("status") in ("computed", "computed_approximate") else 0.0
    # Grounding and cross-generator corroboration dominate; a ready test, panel consensus and link coverage
    # add; a documented counter-argument subtracts. Not a probability — a transparent ranking aid.
    return round(2.0 * grounded + 1.5 * corroborated + 1.0 * testable + 1.0 * consensus
                 + 0.8 * coverage + 0.5 * math_ok - 0.7 * disputed, 4)


def hypothesize_one(app, topic, *, namespace=None, max_claims=12):
    """Run both generators + the panel + the math checker over ``topic`` for one KB; return a ranked receipt."""
    session = uuid4().hex
    concept_claims, concept_receipt = _conceptual_claims(app, topic)
    frontier_claims, frontier_receipt = _frontier_claims(app, topic, session)
    claims = _merge(concept_claims, frontier_claims)
    for claim in claims:
        claim["evaluation"] = _evaluate(app, claim)
        claim["math"] = _math_check(app, claim["text"])
        claim["score"] = _score(claim)
    claims.sort(key=lambda claim: claim["score"], reverse=True)
    return dict(schema=SCHEMA, topic=topic,
                namespace=namespace if namespace is not None else getattr(app, "namespace", None),
                claim_status="UNVERIFIED_HYPOTHESIS", promotion="blocked", index_write=False,
                generators=dict(conceptual_frontier=concept_receipt, frontier=frontier_receipt),
                claims=claims[:max_claims], total_claims=len(claims))

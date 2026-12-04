"""Typed internal adapters over the existing CPU-LLM routes (Design 01 section 3).

Each adapter calls an existing *internal* executor - never the public ``ask`` -
and converts its response into a ``NodeReceipt`` with explicit claims, evidence
and status. Specialist preconditions, guards, strict-evidence refusals and
publication restrictions stay inside the existing executors; an adapter cannot
relax them. The original response is kept in memory so a single-task run can
return exactly what the standalone route would have returned.
"""

from __future__ import annotations

import time
from typing import Any, Iterable

from cpu_llm.compound.domains import IntelligenceDomain as D
from cpu_llm.compound.policy import Feature
from cpu_llm.compound.registry import Engine, RiskTier, manifest
from cpu_llm.compound.schemas import (Claim, EpistemicStatus, EvidenceRef, NodeReceipt, Provenance, ReceiptStatus,
                                      TaskEnvelope, UnknownStatus, epistemic_from_legacy)

_RECEIPT_FOR = {
    "blocked": ReceiptStatus.BLOCKED, "unavailable": ReceiptStatus.FAILED, "partial": ReceiptStatus.INCOMPLETE,
    "needs_clarification": ReceiptStatus.INCOMPLETE, "unsupported": ReceiptStatus.UNSUPPORTED,
}


def _evidence(items: Iterable[Any], source_class: str | None = None) -> list[EvidenceRef]:
    refs, seen = [], set()
    for item in items or ():
        if not isinstance(item, dict) or not item.get("document_id"):
            continue
        ref = EvidenceRef.from_citation(item, source_class=source_class)
        if ref.evidence_id not in seen:
            seen.add(ref.evidence_id)
            refs.append(ref)
    return refs


def legacy_receipt(task: TaskEnvelope, version: str, response: dict[str, Any], *, ctx,
                   started: float) -> NodeReceipt:
    """Convert an existing node response. Unknown statuses become an ``invalid`` receipt."""
    status_text = str(response.get("answer_status") or response.get("status") or "unavailable")
    prov = Provenance(origin=task.capability_id, origin_version=version, task_id=task.task_id,
                      snapshot_id=ctx.snapshot_id)
    receipt = NodeReceipt(task_id=task.task_id, capability_id=task.capability_id, capability_version=version,
                          status=_RECEIPT_FOR.get(status_text, ReceiptStatus.OK), answer_status=status_text,
                          text=str((response.get("reply") or {}).get("text") or ""),
                          duration_ms=round((time.perf_counter() - started) * 1000, 2), _legacy=response)
    try:
        epistemic = epistemic_from_legacy(status_text)
    except UnknownStatus as exc:
        receipt.status = ReceiptStatus.FAILED
        receipt.errors.append(dict(kind="unknown_status", message=str(exc)))
        receipt.complete = False
        return receipt
    receipt.evidence = _evidence(response.get("answer_evidence"))
    judgment = response.get("judgment") or {}
    receipt.complete = bool(judgment.get("complete", status_text not in ("partial", "unavailable")))
    if response.get("error"):
        receipt.errors.append(dict(kind=str((response["error"] or {}).get("kind", "error")), message="node error"))
    claims: list[Claim] = []
    frontier = response.get("frontier") or {}
    invention = response.get("invention") or {}
    if frontier.get("hypotheses"):
        receipt.typed_output["hypotheses"] = list(frontier["hypotheses"])
        if frontier.get("topic_match"):
            receipt.typed_output["topic_match"] = dict(frontier["topic_match"])
        receipt.stop_reason = frontier.get("stop_reason")
        for item in frontier["hypotheses"]:
            claims.append(Claim(text=item["text"], status=EpistemicStatus.UNVERIFIED_HYPOTHESIS, provenance=prov,
                                evidence=tuple(_evidence(item.get("citations"))), modality="hypothetical"))
    elif invention.get("proposals"):
        receipt.typed_output["proposals"] = list(invention["proposals"])
        for item in invention["proposals"]:
            text = str(item.get("proposal") or "")
            if text:
                claims.append(Claim(text=text, status=EpistemicStatus.UNVERIFIED_HYPOTHESIS, provenance=prov,
                                    evidence=tuple(_evidence(item.get("premises"))), modality="hypothetical"))
    elif response.get("compound_hypotheses"):
        # Discovery Synthesis and Bridge: typed candidates whose premises are exact source spans.
        receipt.typed_output["hypotheses"] = list(response["compound_hypotheses"])
        for item in response["compound_hypotheses"]:
            claims.append(Claim(text=item["text"], status=EpistemicStatus.UNVERIFIED_HYPOTHESIS, provenance=prov,
                                evidence=tuple(_evidence(p.get("evidence") for p in item.get("premises") or ())),
                                modality="hypothetical"))
    elif response.get("deepen"):
        receipt.typed_output["deepen"] = response["deepen"]
        hypothesis = response["deepen"].get("hypothesis")
        text = hypothesis.get("text") if isinstance(hypothesis, dict) else hypothesis
        if isinstance(text, str) and text:
            claims.append(Claim(text=text, status=EpistemicStatus.UNVERIFIED_HYPOTHESIS, provenance=prov,
                                evidence=tuple(receipt.evidence[:40]), modality="hypothetical"))
    elif epistemic in (EpistemicStatus.COMPUTED_VERIFIED, EpistemicStatus.COMPUTED_APPROXIMATE):
        math = response.get("math") or {}
        receipt.typed_output["math"] = {k: math.get(k) for k in ("problem", "answer", "verification") if k in math}
        if receipt.text:
            claims.append(Claim(text=receipt.text.splitlines()[0], status=epistemic, provenance=prov,
                                proof_ids=(f"math:{task.task_id}",)))
    elif epistemic is EpistemicStatus.DERIVED:
        proof = response.get("inference") or {}
        claims.append(Claim(text=receipt.text.splitlines()[0] if receipt.text else "derived conclusion",
                            status=epistemic, provenance=prov, evidence=tuple(receipt.evidence),
                            proof_ids=(str(proof.get("proof_id") or f"inference:{task.task_id}"),)))
    elif epistemic is EpistemicStatus.SUPPORTED:
        # The exact quotes are the factual atoms; the reply only presents them.
        for ref in receipt.evidence:
            if not ref.quote.strip():          # a citation without its text is not a factual atom
                continue
            claims.append(Claim(text=ref.quote, status=EpistemicStatus.SUPPORTED, provenance=prov, evidence=(ref,),
                                **Claim.surface_features(ref.quote)))
    elif epistemic is EpistemicStatus.CONFLICTING_EVIDENCE:
        receipt.uncertainty = "sources disagree"
    receipt.claims = claims
    if epistemic is EpistemicStatus.INSUFFICIENT_EVIDENCE:
        receipt.uncertainty = "the authorized sources do not settle this"
    return receipt


class _Node(Engine):
    version = "1.16.0+compound.1"

    def _run(self, ctx, task, services) -> dict[str, Any]:  # pragma: no cover - interface
        raise NotImplementedError

    def run(self, ctx, task, services) -> NodeReceipt:
        started = time.perf_counter()
        response = self._run(ctx, task, services)
        return legacy_receipt(task, self.manifest.version, response, ctx=ctx, started=started)


def _common(**values):
    values.setdefault("failure_codes", ("blocked", "unavailable", "insufficient_evidence", "needs_clarification"))
    return values


class CoreAnswer(_Node):
    """The ordinary ChorusGraph pipeline (guard, retrieval, channels, reasoning, reply)."""

    manifest = manifest(
        "core.answer", "1.16.0", D.DETERMINISTIC,
        ["factual", "comparison", "arithmetic", "deep_retrieval", "conversation"],
        "Grounded answer from authorized sources through the existing ChorusGraph pipeline, with exact quotes, "
        "graph arithmetic and abstention.",
        produces=["supported", "insufficient_evidence", "conflicting_evidence", "computed_verified"],
        limitations=["Answers only from ingested sources", "A source-supported claim is not proof of world truth"],
        verification="exact_span_audit", strict_compatible=False, priority=10, estimated_latency_ms=1500,
        **_common())

    def _run(self, ctx, task, services):
        options = dict(caller=ctx.caller, as_of=ctx.as_of, deep=bool(task.typed_input.get("deep")))
        return services.app._ask_single(task.typed_input["query"], None, **options)


class StrictEvidence(_Node):
    manifest = manifest(
        "core.strict_evidence", "1.16.0", D.DETERMINISTIC, ["strict_lookup"],
        "Literal-evidence answers: bounded exact quotes, exact arithmetic or refusal. No learned generation.",
        produces=["supported", "computed_verified", "insufficient_evidence"], strict_compatible=True,
        verification="literal_quote_match", priority=5, estimated_latency_ms=800, **_common())

    def _run(self, ctx, task, services):
        from cpu_llm.strict_evidence import answer
        return answer(services.app, task.typed_input["query"], caller=ctx.caller, as_of=ctx.as_of)


class MathNode(_Node):
    manifest = manifest(
        "symbolic.math", "1.16.0", D.SYMBOLIC, ["math"],
        "Allow-listed parsing and budgeted solving; publishes only after an independent check.",
        produces=["computed_verified", "computed_approximate", "invalid"], verification="independent_recheck",
        limitations=["Supported problem families only"], priority=20, cacheable=True, **_common())

    def _run(self, ctx, task, services):
        from cpu_llm.math_node import execute_math, math_seed
        from cpu_llm.output_rendering import render_response
        problem = task.typed_input.get("problem") or (math_seed(task.typed_input["query"], forced=True) or [None])[0]
        if problem is None:
            return dict(status="needs_clarification", answer_status="needs_clarification",
                        reply=dict(text="State the problem to compute."))
        return render_response(execute_math(services.app, task.typed_input["query"], problem, strict=ctx.strict))


class InferenceNode(_Node):
    manifest = manifest(
        "symbolic.inference", "1.16.0", D.SYMBOLIC, ["inference"],
        "Replayable rule proofs over an authorized snapshot.",
        produces=["derived", "insufficient_evidence", "contradicted"], verification="replayable_proof",
        priority=20, **_common())

    def _run(self, ctx, task, services):
        from cpu_llm.inference import execute_inference, request_from
        query = task.typed_input["query"]
        return execute_inference(services.app, query, request_from(query, task.typed_input.get("inference")),
                                 caller=ctx.caller, as_of=ctx.as_of, strict=ctx.strict)


class FrontierNode(_Node):
    manifest = manifest(
        "discovery.frontier", "1.16.0", D.DISCOVERY, ["frontier", "research"],
        "Ranked UNVERIFIED_HYPOTHESIS entries from relation combinations across the knowledge base.",
        produces=["unverified_hypothesis"], hypothesis=True, verification="abductive_deductive_filters",
        limitations=["Corpus-level novelty only", "Never promoted or indexed"], priority=40,
        estimated_latency_ms=8000, **_common())

    def _run(self, ctx, task, services):
        from cpu_llm.frontier import execute_frontier, finish_frontier_response, validate_frontier_option
        options = validate_frontier_option(task.typed_input.get("options") or True)
        result = execute_frontier(services.app, task.typed_input["query"], task.typed_input["topic"],
                                  options=options, caller=ctx.caller, as_of=ctx.as_of, strict=ctx.strict)
        return finish_frontier_response(result)


class DeepenNode(_Node):
    manifest = manifest(
        "discovery.deepen", "1.16.0", D.DISCOVERY, ["deepen"],
        "Evidence for and against each link of one hypothesis, predictions, confounders and a test plan.",
        produces=["unverified_hypothesis"], hypothesis=True, verification="link_evidence_review",
        priority=45, estimated_latency_ms=6000, **_common())

    def _run(self, ctx, task, services):
        from cpu_llm.deepen import execute_deepen, finish_deepen_response
        return finish_deepen_response(execute_deepen(services.app, task.typed_input["query"],
                                                     task.typed_input["hypothesis"], caller=ctx.caller,
                                                     as_of=ctx.as_of, strict=ctx.strict))


class InventionNode(_Node):
    manifest = manifest(
        "discovery.invention", "1.16.0", D.DISCOVERY, ["invention", "research"],
        "Bounded cross-chunk design hypotheses with cited premises (up to eight).",
        produces=["unverified_hypothesis"], hypothesis=True, verification="cited_premises",
        limitations=["Can vary between runs"], priority=42, estimated_latency_ms=6000, **_common())

    def _run(self, ctx, task, services):
        from cpu_llm.invention import execute_invention, finish_invention_response
        return finish_invention_response(execute_invention(
            services.app, task.typed_input["query"],
            task.typed_input.get("seed") or task.typed_input.get("topic") or task.typed_input["query"],
            caller=ctx.caller, as_of=ctx.as_of, strict=ctx.strict,
            research_scan_fallback=bool(task.typed_input.get("research_scan_fallback"))))


class CrossDomainNode(_Node):
    manifest = manifest(
        "analogical.cross_domain", "1.16.0", D.ANALOGICAL, ["cross_domain"],
        "Joins scoped premises across selected knowledge bases; numeric claims go to Constraint Check.",
        produces=["unverified_hypothesis", "insufficient_evidence"], hypothesis=True, priority=44, **_common())

    def _run(self, ctx, task, services):
        from cpu_llm.crossdomin import execute_cross_domain
        from cpu_llm.invention import finish_invention_response
        seed = task.typed_input["seed"]
        return finish_invention_response(execute_cross_domain(
            services.app, task.typed_input["query"], seed, caller=ctx.caller, as_of=ctx.as_of, strict=ctx.strict,
            constraint_only=task.typed_input["query"].partition(":")[0].strip().casefold() == "constraint check"))


class DocumentNode(_Node):
    manifest = manifest(
        "presentation.document", "1.16.0", D.PRESENTATION, ["document"],
        "Sectioned cited documents from one bounded authorized snapshot.",
        produces=["supported", "insufficient_evidence"], verification="exact_quotes_and_coverage",
        strict_compatible=False, priority=30, estimated_latency_ms=5000, **_common())

    def _run(self, ctx, task, services):
        from cpu_llm.document_workflow import execute_document, plan_document, plan_long_overview
        query = task.typed_input["query"]
        plan = plan_document(query) or plan_long_overview(query)
        if plan is None:
            return services.app._ask_single(query, None, caller=ctx.caller, as_of=ctx.as_of)
        return execute_document(services.app, query, plan, caller=ctx.caller, as_of=ctx.as_of, strict=ctx.strict)


class FinanceChecks(_Node):
    """The existing RefundProof, LedgerCovenant and Ledgerlock validators (pure functions)."""

    manifest = manifest(
        "finance.checks", "1.16.0", D.FINANCIAL, ["finance"],
        "Existing RefundProof, LedgerCovenant and Ledgerlock checks over supplied fields.",
        required_evidence="supplied_fields", produces=["computed_verified", "insufficient_evidence"],
        verification="exact_scaled_integer_arithmetic", concurrency_safe=True, cacheable=True,
        strict_compatible=False, priority=25, feature=Feature.FINANCE_ASSISTANT, **_common())

    def _run(self, ctx, task, services):
        from cpu_llm.finance import validate_message
        if services.app.guard.check(task.typed_input["query"]).decision != "allow":
            return dict(status="blocked", answer_status="blocked", reply=dict(text="Request blocked."))
        result = validate_message(task.typed_input["query"], forced=True)
        checks = result.get("checks") or []
        status = "computed" if checks and all(c.get("completed") for c in checks) else "insufficient_evidence"
        return dict(status=status, answer_status=status, reply=dict(text=result.get("text") or ""),
                    finance=result, judgment=dict(complete=bool(checks)))


CPU_ENGINES = (CoreAnswer, StrictEvidence, MathNode, InferenceNode, FrontierNode, DeepenNode, InventionNode,
               CrossDomainNode, DocumentNode, FinanceChecks)


def register_cpu_engines(registry) -> None:
    for engine in CPU_ENGINES:
        if not registry.has(engine.manifest.capability_id):
            registry.register(engine())


# The documented risk of every CPU adapter: read-only analysis.
assert all(e.manifest.risk_tier is RiskTier.READ_ONLY for e in CPU_ENGINES)

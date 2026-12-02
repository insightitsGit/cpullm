"""Deterministic arbitration and the single response owner (Design 01 step 7).

Arbitration builds exactly one response from receipts and the claim ledger:

* A single-task run returns the standalone route's own response unchanged (so the
  existing contract holds), with an ``orchestration`` sidecar.
* A multi-task run composes labelled sections. Hypotheses are always labelled
  ``UNVERIFIED_HYPOTHESIS``; computed results say how they were checked; refusals
  stay refusals. Nothing is promoted.
* Aligned conflicts are quarantined and shown with both sides; status becomes
  ``conflicting``. No majority vote, no confidence averaging.
"""

from __future__ import annotations

import copy
from typing import Any

from cpu_llm.compound.schemas import NodeReceipt, ReceiptStatus, citation_text

ORCHESTRATION_SCHEMA = "compound-orchestration-v1"

FACT_STATUSES = frozenset({"answered", "evidence_quote", "computed", "computed_approximate", "derived_inference"})
HYPOTHESIS_STATUSES = frozenset({"hypotheses", "shortage", "research_question", "deepened"})

_LABEL = {
    "answered": "Source-backed", "evidence_quote": "Source-backed", "derived_inference": "Derived (rule proof)",
    "computed": "Computed (exact check)", "computed_approximate": "Computed (numeric check)",
    "hypotheses": "UNVERIFIED_HYPOTHESIS", "shortage": "UNVERIFIED_HYPOTHESIS",
    "research_question": "UNVERIFIED_HYPOTHESIS", "deepened": "UNVERIFIED_HYPOTHESIS",
    "insufficient_evidence": "Not established by the sources", "unsupported": "Not established by the sources",
    "conflicting": "Sources disagree", "contradicted": "Contradicted by the sources",
    "needs_clarification": "Needs clarification", "blocked": "Blocked", "unavailable": "Unavailable",
    "partial": "Partial (budget reached)", "review_required": "Requires qualified human review",
    "external_unverified": "External model output, unverified",
}


def _effective(planned: list, receipts: dict[str, NodeReceipt], executed: list) -> dict[str, NodeReceipt]:
    """A follow-up deeper retrieval supersedes its parent only when it produced source support."""
    effective = {}
    for task in planned:
        receipt = receipts[task.task_id]
        for child in executed:
            if child.parent_id == task.task_id and child.goal == "deep_retrieval":
                deeper = receipts.get(child.task_id)
                if deeper is not None and deeper.answer_status in FACT_STATUSES:
                    receipt = deeper
        effective[task.task_id] = receipt
    return effective


def aggregate_status(statuses: list[str], *, conflicts: bool) -> str:
    if any(s == "needs_clarification" for s in statuses):
        return "needs_clarification"
    if conflicts:
        return "conflicting"
    if statuses and len(set(statuses)) == 1:
        return statuses[0]
    if statuses and all(s in FACT_STATUSES for s in statuses):
        return "answered"
    if statuses and all(s in HYPOTHESIS_STATUSES for s in statuses):
        return "hypotheses"
    if statuses and all(s in ("insufficient_evidence", "unsupported") for s in statuses):
        return "insufficient_evidence"
    return "partial"


def _gap_status(gap) -> str:
    return gap.status


def arbitrate(*, ctx, plan, receipts: dict[str, NodeReceipt], executed: list, run, stop_reason: str,
              interpretation: dict | None = None) -> dict[str, Any]:
    planned = [t for t in plan.tasks if t.origin == "plan"]
    effective = _effective(planned, receipts, executed)
    conflicts = run.ledger.conflicts
    # Group producers of the same prompt task (research fans out to several engines).
    by_key: dict[str, list] = {}
    for task in planned:
        by_key.setdefault(task.task_id.split(".", 1)[0], []).append(task)
    reported_follow_ups = [t for t in executed if t.origin == "follow_up" and t.goal != "deep_retrieval"]
    single = (len(plan.specs) == 1 and len(planned) == 1 and not plan.gaps and not conflicts
              and not reported_follow_ups)
    sidecar = dict(
        schema=ORCHESTRATION_SCHEMA, mode=ctx.mode, request=ctx.public(), plan=plan.public(),
        plan_digest=plan.digest, stop_reason=stop_reason,
        executed=[receipts[t.task_id].summary() for t in executed],
        follow_ups=[dict(task_id=t.task_id, parent_id=t.parent_id, goal=t.goal) for t in executed if t.origin == "follow_up"],
        ledger=run.ledger.summary(), budget=run.budget.snapshot(),
        versions={t.capability_id: run.registry.get(t.capability_id).manifest.version for t in executed},
        response_owner="meta_orchestrator", hypotheses_promoted=0, index_writes=0,
        external_calls=list(run.external_calls))
    if interpretation is not None:
        sidecar["interpretation"] = interpretation
    if single:
        receipt = effective[planned[0].task_id]
        if receipt._legacy is not None:
            response = copy.deepcopy(receipt._legacy)
            if receipt is not receipts[planned[0].task_id]:
                sidecar["superseded_by_follow_up"] = receipt.task_id
        else:
            response = _plain_response(ctx, receipt)
        sidecar["publication"] = dict(decision="single_task_passthrough", task_id=receipt.task_id,
                                      answer_status=response.get("answer_status"))
        response["orchestration"] = sidecar
        sidecar["decision_digest"] = _decision_digest(sidecar)
        return response
    sections, entries, evidence, statuses = [], [], [], []
    for spec in plan.specs:
        gap = next((g for g in plan.gaps if g.task_key == spec.task_key), None)
        if gap is not None:
            statuses.append(_gap_status(gap))
            entries.append(dict(id=spec.task_key, query=spec.query, status=gap.status, reason=gap.reason))
            sections.append(f"{spec.task_key} [{_LABEL.get(gap.status, gap.status)}] {gap.reason}")
            continue
        for task in by_key.get(spec.task_key, []):
            receipt = effective[task.task_id]
            status = receipt.answer_status or ("blocked" if receipt.status is ReceiptStatus.BLOCKED else "unavailable")
            if receipt.status in (ReceiptStatus.BUDGET_EXHAUSTED, ReceiptStatus.TIMED_OUT, ReceiptStatus.CANCELLED):
                status = "partial"
            statuses.append(status)
            text = receipt.text.strip() or "; ".join(e["message"] for e in receipt.errors) or "No result."
            label = _LABEL.get(status, status)
            sections.append(f"{spec.task_key} [{label}] {text}")
            evidence.extend((receipt._legacy or {}).get("answer_evidence") or [])
            entries.append(dict(id=spec.task_key, task_id=task.task_id, capability=task.capability_id,
                                query=spec.query, status=status, result=receipt._legacy or _plain_response(ctx, receipt)))
    # Follow-up research checks (Deepen) are reported as their own, labelled section.
    for task in executed:
        if task.origin == "follow_up" and task.goal in ("deepen", "discovery_repair", "discovery_synthesis"):
            receipt = receipts[task.task_id]
            sections.append(f"{task.task_id} [{_LABEL.get(receipt.answer_status or '', 'UNVERIFIED_HYPOTHESIS')}] "
                            f"{receipt.text.strip() or 'No result.'}")
            entries.append(dict(id=task.task_id, task_id=task.task_id, capability=task.capability_id,
                                query=task.typed_input.get("query"), status=receipt.answer_status, follow_up=True))
    if conflicts:
        lines = ["Conflicting sources (shown, not resolved):"]
        for conflict in conflicts:
            left, right = run.ledger.claims[conflict.left], run.ledger.claims[conflict.right]
            lines.append(f"- {left.text} [{', '.join(e.document_id for e in left.evidence)}]")
            lines.append(f"- {right.text} [{', '.join(e.document_id for e in right.evidence)}]")
        sections.append("\n".join(lines))
    status = aggregate_status(statuses, conflicts=bool(conflicts))
    if stop_reason not in ("completed",) and status == "answered":
        status = "partial"
    text = "\n\n".join(sections)
    seen, unique = set(), []
    for item in evidence:
        key = (item.get("document_id"), item.get("start"), item.get("end"), citation_text(item))
        if key not in seen:
            seen.add(key)
            unique.append(item)
    response = dict(message=ctx.question, tenant_id=ctx.tenant_id, status=status, answer_status=status, answer=None,
                    audit_passed=False, needs_clarification=status == "needs_clarification",
                    answer_evidence=unique, reply=dict(text=text, body=text, answer_status=status),
                    task_results=entries, incomplete=stop_reason != "completed" or status == "partial",
                    stop_reason=None if stop_reason == "completed" else stop_reason,
                    judgment=dict(schema="compound-judgment-v1", outcome=status, verification="per_task_and_ledger",
                                  complete=stop_reason == "completed" and status not in ("partial",)))
    sidecar["publication"] = dict(decision="composed", sections=len(sections), conflicts=len(conflicts),
                                  answer_status=status)
    sidecar["decision_digest"] = _decision_digest(sidecar)
    response["orchestration"] = sidecar
    return response


def _plain_response(ctx, receipt: NodeReceipt) -> dict[str, Any]:
    status = receipt.answer_status or "unavailable"
    text = receipt.text or "; ".join(e["message"] for e in receipt.errors) or "No result."
    return dict(message=ctx.question, tenant_id=ctx.tenant_id, status=status, answer_status=status,
                reply=dict(text=text, body=text), answer_evidence=[e.__dict__ for e in receipt.evidence],
                audit_passed=False)


def _decision_digest(sidecar: dict[str, Any]) -> str:
    """Replayable decisions: plan, receipt statuses and publication; excludes timings."""
    from cpu_llm.compound.schemas import digest
    executed = [{k: v for k, v in r.items() if k not in ("usage",)} for r in sidecar["executed"]]
    return digest([sidecar["plan_digest"], executed, sidecar.get("publication"), sidecar["stop_reason"],
                   sidecar["ledger"]["conflicts"]])

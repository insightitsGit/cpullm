"""Opt-in trusted current-corpus experiment, not the historical reviewed replay.

No production route or answer promotion. Original engine executes first.
The driver must supply an authorized snapshot captured before the original call.
"""
import json
import os
from hashlib import sha256

from cpu_llm.access import CallerContext, source_allowed

FLAG = "CPU_LLM_SUN_ORIGINAL_OVERLAY"


def _digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                             ensure_ascii=False).encode()).hexdigest()


def _rows(rows, scope):
    result = {}
    for row in rows:
        doc, text = row["document_id"], row["chunk_text"]
        if not isinstance(doc, str) or not isinstance(text, str) or not text or not source_allowed(doc, scope):
            raise ValueError("invalid scoped row")
        if doc in result and result[doc] != text:
            raise ValueError("conflicting source")
        result[doc] = text
    return result


def snapshot(app, context):
    """Bounded exact scoped bytes, not an approval or historical snapshot."""
    if not isinstance(context, CallerContext) or context.tenant_id != app.tenant_id or not context.allowed_sources:
        raise PermissionError("missing scope")
    rows, _ = app.index.strict_source_rows(context.allowed_sources, max_rows=256)
    return _rows(rows, context.allowed_sources)


def run_overlay(app, message, baseline, *, context, original_snapshot, options=None):
    from cpu_llm.semantic_understanding_node import eligibility_rejection, _execute_receipt
    from cpu_llm.scenario_context import parse_scenario, execute_scenario
    from cpu_llm.semantic_hops import MAX_ROWS
    from cpu_llm.strict_evidence import requested

    receipt = dict(schema="sun-original-overlay-v1", promotion="blocked", index_write=False,
                   verifier_replayed_candidate=False, candidate_decision=None)
    def stop(status, **extra):
        return dict(receipt, status=status, **extra)
    if os.getenv(FLAG) != "1":
        return stop("disabled")
    if not isinstance(context, CallerContext) or context.tenant_id != app.tenant_id or not context.allowed_sources:
        return stop("access_denied")
    opts = options or {}
    rejection = eligibility_rejection(baseline, opts)
    if rejection:
        return stop("protected_baseline", reason=rejection)
    if (not isinstance(message, str) or requested(message, bool(getattr(app, "strict_evidence", False)))[0]
            or app.guard.check(message).decision != "allow"):
        return stop("protected_request")
    # This first adapter is intentionally limited to the authenticated legacy
    # scenario path; never reroute a rejected/compound native request.
    plan = parse_scenario(message)
    if (plan is None or baseline.get("scenario_context") != plan
            or baseline.get("tenant_id") != context.tenant_id
            or baseline.get("caller_id") != context.caller_id
            or baseline.get("request_id") != context.request_id
            or baseline.get("message") != message):
        return stop("request_contract_mismatch")
    try:
        live = snapshot(app, context)
        if live != original_snapshot:
            return stop("snapshot_changed")
        seed = baseline.get("passages") or []
        if len(seed) > MAX_ROWS:
            return stop("seed_budget")
        seed_text = _rows(seed, context.allowed_sources)
        if any(live.get(doc) != text for doc, text in seed_text.items()):
            return stop("seed_mismatch")
        receipt["handoff"] = dict(
            request_sha256=_digest([context.tenant_id, context.caller_id, context.request_id,
                                    sorted(context.allowed_sources), message]),
            snapshot_sha256=_digest(live), foundation_release=app.foundation.release,
            baseline_sha256=_digest([baseline["answer_status"], baseline.get("answer"),
                                    baseline.get("reply"), list(seed_text.items())]),
            original_sources=[dict(document_id=doc, source_sha256=sha256(text.encode()).hexdigest())
                              for doc, text in seed_text.items()])
        def provider(app, raw, parsed, caller, opts):
            # Fresh rows carry native vector metadata, not mutable baseline objects.
            fresh = app.index.current_chunks_by_ids(list(seed_text)) if seed_text else []
            if _rows(fresh, context.allowed_sources) != seed_text:
                raise ValueError("stale seed")
            by_id = {row["document_id"]: row for row in fresh}
            candidate = execute_scenario(app, raw, parsed, caller, opts,
                                         overlay_rows=[by_id[doc] for doc in seed_text])
            actual = _rows(candidate["passages"], context.allowed_sources)
            if not seed_text.items() <= actual.items() or not actual.items() <= live.items():
                raise ValueError("candidate source mismatch")
            # Hop proof is advisory in the old receipt. For the overlay only,
            # independently recompile on the final exact union and require the
            # same decision. This never changes the original engine response.
            hop = candidate.get("semantic_hops") or {}
            if hop.get("verified_candidate") and not candidate.get("answer_evidence"):
                from cpu_llm.logical_binding import bind_compiled
                graph = app.knowledge_graph
                rows = candidate["passages"]
                stored = graph.semantic_for_documents(rows, allowed=context.allowed_sources)
                checked = bind_compiled(rows, stored, parsed["question"], parsed["scenario"],
                    release=app.foundation.release, scope=context.allowed_sources, nlp=graph.semantic_parser(),
                    **({"semantic_contract":candidate["semantic_contract"]} if candidate.get("semantic_contract") else {}))
                if (checked.get("proof_verified") and checked.get("decision")==hop["proof"].get("decision")
                        and checked.get("status")==hop["proof"].get("status")):
                    candidate = dict(candidate, condition_binding=checked, status="derived_inference",
                                     answer_status="derived_inference", answer_evidence=checked["evidence"])
            return candidate
        shadow = _execute_receipt(app, message, message, baseline, context=context,
                                  options=opts, provider=provider)
        if snapshot(app, context) != live or app.foundation.release != receipt["handoff"]["foundation_release"]:
            return stop("snapshot_changed")
        if not shadow:
            return stop("no_candidate")
        return dict(receipt, status=shadow["status"], shadow=shadow,
                    verifier_replayed_candidate=shadow.get("verifier_replayed_candidate", False),
                    candidate_decision=shadow.get("candidate_decision"))
    except Exception as error:
        return stop("contract_error", error_kind=type(error).__name__)

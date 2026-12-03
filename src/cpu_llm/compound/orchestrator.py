"""Meta-Intelligence Orchestrator (Design 01).

Request -> guard and authorization -> intent and decomposition -> meta-planner ->
bounded DAG execution -> claim ledger -> arbitration -> one response.

It is opt-in: ``app.ask(question, orchestration={"mode": "adaptive"})``. The
default ``ask`` path is untouched. Strict evidence always wins: under strict mode
only strict-compatible engines are eligible and no external or hypothesis
capability is ever planned.
"""

from __future__ import annotations

from typing import Any, Mapping

from cpu_llm.compound.arbitration import arbitrate
from cpu_llm.compound.budget import OPERATOR_CEILINGS, ExecutionBudget, resolve_limits
from cpu_llm.compound.context import RequestContext
from cpu_llm.compound.executor import execute, follow_up_policy
from cpu_llm.compound.intent import decompose
from cpu_llm.compound.planner import build_plan
from cpu_llm.compound.policy import Feature
from cpu_llm.compound.services import RunState, services_for

MODES = ("legacy", "adaptive", "research")
_BUDGET_KEYS = ("max_rounds", "max_node_calls", "max_seconds", "max_parallel", "max_external_calls",
                "max_tokens_out", "max_tokens_in", "max_cost_micro_usd", "max_claims", "max_candidates")
_OPTION_KEYS = frozenset({"mode", "deepen_top", "trace", "interpret", "synthesis", "fallback", *_BUDGET_KEYS})
SYNTHESIS_POLICIES = ("auto", "always", "never")
# Statuses after which the orchestrator may call the application's ExternalLLMFallback.
FALLBACK_TRIGGERS = ("unsupported", "insufficient_evidence", "partial")
_FALLBACK_KEYS = frozenset({"enabled", "on"})
_SENSITIVE_INTENTS = frozenset({"healthcare", "finance"})
# Specialist flags that already own a standalone route. Combining them with orchestration is rejected
# before retrieval, as the existing one-specialist-per-call rule requires.
CONFLICTING_FLAGS = ("frontier", "deepen", "invent", "nammade", "cycle_search", "inference", "compute",
                     "payment", "authority", "objective", "hypothesis", "causal_graph")


def validate_orchestration(option: Any) -> dict[str, Any] | None:
    """Validate the public option. ``None`` or mode ``legacy`` means the existing path."""
    if option is None or option is False:
        return None
    if option is True:
        option = {"mode": "adaptive"}
    if not isinstance(option, Mapping):
        raise ValueError("orchestration must be a boolean or an object")
    unknown = set(option) - _OPTION_KEYS
    if unknown:
        raise ValueError("unknown orchestration option: " + ", ".join(sorted(unknown)))
    mode = option.get("mode", "adaptive")
    if mode not in MODES:
        raise ValueError("orchestration mode must be legacy, adaptive or research")
    if mode == "legacy":
        return None
    deepen_top = option.get("deepen_top")
    if deepen_top is not None and (type(deepen_top) is not int or not 0 <= deepen_top <= 5):
        raise ValueError("deepen_top must be an integer from 0 to 5")
    for key in ("trace", "interpret"):
        if key in option and type(option[key]) is not bool:
            raise ValueError(f"{key} must be a boolean")
    if option.get("synthesis", "auto") not in SYNTHESIS_POLICIES:
        raise ValueError("synthesis must be auto, always or never")
    out = dict(option, mode=mode)
    if "fallback" in option:
        out["fallback"] = validate_fallback(option["fallback"])
    return out


def validate_fallback(option: Any) -> dict[str, Any]:
    """``fallback``: true/false or {"enabled": bool, "on": [statuses]}. Default trigger: unsupported."""
    if type(option) is bool:
        option = {"enabled": option}
    if not isinstance(option, Mapping):
        raise ValueError("fallback must be a boolean or an object")
    unknown = set(option) - _FALLBACK_KEYS
    if unknown:
        raise ValueError("unknown fallback option: " + ", ".join(sorted(unknown)))
    enabled = option.get("enabled", True)
    if type(enabled) is not bool:
        raise ValueError("fallback.enabled must be a boolean")
    on = option.get("on", ["unsupported"])
    if not isinstance(on, (list, tuple)) or not on or any(s not in FALLBACK_TRIGGERS for s in on):
        raise ValueError("fallback.on must list statuses from: " + ", ".join(FALLBACK_TRIGGERS))
    return dict(enabled=enabled, on=sorted(set(on)))


def apply_fallback(app, response: dict[str, Any], *, ctx, run, option: Mapping[str, Any] | None) -> dict[str, Any]:
    """The Meta-Orchestrator decides whether the application's ExternalLLMFallback runs (ADR-010).

    The CPU answer is kept; the external text is appended as a labelled, unverified section. Never in
    strict mode, never for healthcare or finance requests, at most one call, inside the run budget.
    """
    import time

    from cpu_llm.compound.audit import GLOBAL_REDACTOR
    fallback = getattr(app, "external_llm_fallback", None)
    status = response.get("answer_status")
    decision = dict(configured=fallback is not None, trigger_status=status, used=False)
    sidecar = response.setdefault("orchestration", {})
    sidecar["fallback"] = decision
    if fallback is None:
        decision["reason"] = "not_configured"
        return response
    option = None if option is None else validate_fallback(option)
    enabled = fallback.enabled if option is None else option["enabled"]
    triggers = ["unsupported"] if option is None else option["on"]
    decision.update(enabled=enabled, on=list(triggers))
    reason = None
    if not enabled:
        reason = "disabled"
    elif ctx.strict:
        reason = "strict_evidence"
    elif status not in triggers:
        reason = "cpu_answer_sufficient" if status not in FALLBACK_TRIGGERS else "status_not_selected"
    elif _SENSITIVE_INTENTS & set(run.intents):
        reason = "sensitive_domain"
    elif not run.budget.can_afford("external_calls"):
        reason = "budget_exhausted"
    if reason is not None:
        decision["reason"] = reason
        return response
    run.budget.charge("external_calls")
    started = time.perf_counter()
    text = fallback.generate_text(ctx.question)
    elapsed = round((time.perf_counter() - started) * 1000, 1)
    call = dict(provider="external_llm_fallback", role="fallback", ok=text is not None, latency_ms=elapsed,
                verification="unverified")
    run.external_calls.append(call)
    sidecar["external_calls"] = list(run.external_calls)
    run.services.audit.append("fallback.call", tenant_id=ctx.tenant_id, outcome="ok" if text is not None else "failed",
                              trigger_status=status, request_id=ctx.request_id)
    if text is None:
        decision["reason"] = "provider_failed"
        return response
    text = GLOBAL_REDACTOR.scrub(text.strip())
    decision.update(used=True, reason="cpu_status_" + str(status), cpu_answer_status=status)
    note = "External model response. CPU-LLM did not verify it against sources."
    cpu_text = (response.get("reply") or {}).get("text") or ""
    combined = (cpu_text + "\n\n" if cpu_text else "") + f"[External model output, unverified] {text}\n\n{note}"
    response.update(status="external_unverified", answer_status="external_unverified", audit_passed=False,
                    external_llm=dict(used=True, verification="unverified", via="meta_orchestrator"))
    response["reply"] = dict(response.get("reply") or {}, text=combined, body=combined,
                             answer_status="external_unverified")
    if isinstance(response.get("judgment"), dict):
        response["judgment"] = dict(response["judgment"], outcome="external_unverified")
    return response


def hybrid_call_need(hybrid: Mapping[str, Any], *, interpret: bool = False) -> int:
    """External calls a hybrid mode needs to complete (the hybrid's own max_calls still applies)."""
    mode = hybrid.get("mode", "cpu_judge")
    rounds = int(hybrid.get("max_rounds", 2 if mode == "mutual" else 1))
    need = {"cpu_judge": 1, "llm_judge": 1, "mutual": rounds + 1, "collaborative": 2, "cross_critique": 2,
            "parallel": max(2, len(hybrid.get("providers") or ()))}.get(mode, 1)
    if hybrid.get("max_calls") is not None:
        need = min(need, int(hybrid["max_calls"]))
    return need + (1 if interpret else 0)


def run_orchestrated(app, message: str, options: Mapping[str, Any], *, caller=None, as_of=None,
                     strict: bool = False, hybrid: Mapping[str, Any] | None = None,
                     services=None) -> dict[str, Any]:
    from cpu_llm.pipeline import _caller_for

    services = services or services_for(app)
    if not services.flags.enabled(Feature.ORCHESTRATION):
        raise ValueError("orchestration is disabled by the operator")
    caller_context = _caller_for(app, caller)          # authentication happens before any engine call
    policy = services.policies.get(app.tenant_id)
    ctx = RequestContext.create(tenant_id=app.tenant_id, question=message, caller_context=caller_context,
                                caller=caller, strict=strict, policy_version=policy.policy_version, as_of=as_of,
                                mode=options["mode"],
                                roles=policy.roles_for(None if caller_context is None else caller_context.caller_id))
    limits = resolve_limits(options["mode"], {k: options[k] for k in _BUDGET_KEYS if k in options},
                            ceilings=policy.ceilings)
    if hybrid and not strict and "max_external_calls" not in options:
        # The caller chose a hybrid mode; size the external-call budget for it, within operator ceilings.
        ceiling = {**OPERATOR_CEILINGS, **(policy.ceilings or {})}["max_external_calls"]
        limits["max_external_calls"] = min(ceiling, max(limits.get("max_external_calls", 0),
                                                        hybrid_call_need(hybrid, interpret=bool(options.get("interpret")))))
    run = RunState(app=app, services=services, budget=ExecutionBudget(limits), options=dict(options),
                   hybrid=None if strict or not hybrid else dict(hybrid))
    if app.guard.check(message).decision != "allow":
        return dict(message=message, tenant_id=app.tenant_id, status="blocked", answer_status="blocked",
                    reply=dict(text="Request blocked."), answer_evidence=[],
                    orchestration=dict(schema="compound-orchestration-v1", mode=ctx.mode, stop_reason="blocked",
                                       request=ctx.public()))
    interpretation = None
    if options.get("interpret") and not strict:
        from cpu_llm.compound.hybrid import interpret_input
        interpretation = interpret_input(ctx, run, hybrid or {})
        if interpretation.needs_clarification and interpretation.ambiguities:
            question = "Please clarify: " + "; ".join(interpretation.ambiguities[:3])
            return dict(message=message, tenant_id=app.tenant_id, status="needs_clarification",
                        answer_status="needs_clarification", reply=dict(text=question), answer_evidence=[],
                        orchestration=dict(schema="compound-orchestration-v1", mode=ctx.mode,
                                           stop_reason="needs_clarification", request=ctx.public(),
                                           interpretation=interpretation.public(),
                                           external_calls=list(run.external_calls)))
    # A validated interpretation may normalize spelling; numbers, units, negations and entities are
    # guaranteed unchanged by validate_interpretation. The original text stays in ctx and the receipt.
    routed = interpretation.normalized_input if interpretation is not None and interpretation.normalized_input \
        else message
    specs, intent_receipt = decompose(routed)
    run.intents = [s.intent for s in specs]
    run.event("intent", **intent_receipt)
    plan = build_plan(specs, ctx=ctx, services=services, options=options)
    run.event("plan", digest=plan.digest)
    receipts, executed, stop = execute(plan.tasks, ctx, run, follow_up=follow_up_policy)
    response = arbitrate(ctx=ctx, plan=plan, receipts=receipts, executed=executed, run=run, stop_reason=stop,
                         interpretation=None if interpretation is None else interpretation.public())
    if hybrid and not strict and specs and all(spec.intent == "derive" for spec in specs):
        # Derive asked its own bounded proposer and checked every proposal; a generic producer answer about a
        # proof could only ever be published as unverified, so it is not requested.
        response["hybrid"] = dict(schema="compound-hybrid-v1", mode=hybrid.get("mode"), status="handled_by_node",
                                  providers=[], publication="cpu_result_unchanged",
                                  reason="Derive used its own proposer; every proposal was checked by Derive.")
    elif hybrid and not strict:
        from cpu_llm.compound.hybrid import apply_hybrid
        response = apply_hybrid(response, ctx=ctx, run=run, options=hybrid)
    if not strict and response.get("answer_status") not in ("blocked", "needs_clarification"):
        response = apply_fallback(app, response, ctx=ctx, run=run, option=options.get("fallback"))
    if options.get("trace"):
        response["orchestration"]["trace"] = list(run.events)
    response["orchestration"]["intent"] = intent_receipt
    return response

"""Graph-governed orchestration core for the combined mathematical meta-node.

Adapters are injectable until each existing specialist's concrete API has been
audited and wrapped. This module does not pretend those APIs are interchangeable.
"""
from __future__ import annotations

import random
import time
from collections.abc import Callable, Mapping
from typing import Any

SCHEMA = "math-meta-v1"
DEFAULT_SCENARIOS: dict[str, tuple[str, ...]] = {
    "conceptual_first": ("conceptual", "sun", "operational"),
    "operational_first": ("operational", "conceptual", "sun"),
    "sun_first": ("sun", "conceptual", "operational"),
    "frontier_assisted": ("frontier", "conceptual", "sun", "operational"),
    "llm_assisted": ("llm", "conceptual", "sun", "operational"),
}
_CONTRIBUTED = {"ok", "contributed"}
_FAILED = {"failed", "error", "budget_exhausted", "not_configured"}


def _mapping(value: Any, label: str) -> dict:
    if not isinstance(value, Mapping):
        raise TypeError(f"{label} adapter must return a mapping")
    return dict(value)


def _invoke(handler: Callable, context: dict, label: str) -> dict:
    started = time.monotonic()
    result = _mapping(handler(context), label)
    result.setdefault("node", label)
    result.setdefault("elapsed_seconds", max(0.0, time.monotonic() - started))
    return result


def _order_scenarios(scenarios: Mapping[str, tuple[str, ...]], seed: int | None) -> tuple[int, list[str]]:
    # A recorded seed makes a fresh random start exactly replayable.
    if seed is None:
        import secrets
        seed = secrets.randbits(64)
    rng = random.Random(seed)
    names = list(scenarios)
    rng.shuffle(names)
    return seed, names


def _verification_status(verification: Mapping) -> str:
    strength = verification.get("strength")
    if strength == "exact":
        return "verified_exact"
    if strength == "source_backed":
        return "verified_source_backed"
    if strength in {"numeric", "probabilistic", "approximate"}:
        return "verified_approximate"
    return "verified_with_limited_check"


def solve(
    problem: str,
    *,
    handlers: Mapping[str, Callable[[dict], Mapping]],
    kb_validate: Callable[[dict], Mapping],
    verify: Callable[[dict], Mapping],
    kb_expand: Callable[[dict], Mapping] | None = None,
    seed: int | None = None,
    max_kb_rounds: int = 3,
    max_scenarios: int | None = None,
    scenarios: Mapping[str, tuple[str, ...]] | None = None,
) -> dict:
    """Run KB validation, randomized scenario rotation, and independent verification."""
    if not isinstance(problem, str) or not problem.strip():
        raise ValueError("problem must be a non-empty string")
    if type(max_kb_rounds) is not int or max_kb_rounds < 1:
        raise ValueError("max_kb_rounds must be a positive integer")
    if max_scenarios is not None and (type(max_scenarios) is not int or max_scenarios < 1):
        raise ValueError("max_scenarios must be a positive integer or None")

    registry = dict(scenarios or DEFAULT_SCENARIOS)
    if not registry or any(not name or not stages for name, stages in registry.items()):
        raise ValueError("scenario registry must contain named, non-empty paths")

    started = time.monotonic()
    context = {"problem": problem.strip(), "decomposition": None, "kb": None, "node_results": {}}
    receipt = {
        "schema": SCHEMA, "problem": problem.strip(), "scenario_order": [],
        "scenario_attempts": [], "kb_rounds": [], "accepted_scenario": None,
        "verification": None, "status": "unresolved",
    }

    decompose = handlers.get("decompose")
    if decompose is None:
        receipt.update(status="not_configured", reason="decomposition adapter is not configured")
        receipt["elapsed_seconds"] = time.monotonic() - started
        return receipt
    try:
        decomposition = _invoke(decompose, context, "decompose")
    except Exception as exc:
        receipt.update(status="failed", reason=f"decomposition failed: {type(exc).__name__}: {exc}")
        receipt["elapsed_seconds"] = time.monotonic() - started
        return receipt
    context["decomposition"] = decomposition
    receipt["decomposition"] = decomposition

    # KB validation is a separate bounded inner loop. Missing knowledge is never
    # silently converted into a fact or treated as a successful validation.
    kb_ready = False
    for round_no in range(1, max_kb_rounds + 1):
        try:
            kb = _invoke(kb_validate, context, "kb_validate")
        except Exception as exc:
            kb = {"status": "failed", "error": f"{type(exc).__name__}: {exc}"}
        receipt["kb_rounds"].append({"round": round_no, **kb})
        context["kb"] = kb
        if kb.get("status") == "ready":
            kb_ready = True
            break
        if kb_expand is None or round_no == max_kb_rounds:
            break
        try:
            expansion = _invoke(kb_expand, context, "kb_expand")
        except Exception as exc:
            expansion = {"status": "failed", "error": f"{type(exc).__name__}: {exc}"}
        receipt["kb_rounds"][-1]["expansion"] = expansion
        context.setdefault("kb_expansions", []).append(expansion)
        if expansion.get("status") in _FAILED:
            break

    if not kb_ready:
        receipt.update(
            status="kb_incomplete",
            reason="knowledge-base validation did not reach ready within its budget",
        )
        receipt["elapsed_seconds"] = time.monotonic() - started
        return receipt

    applicable = {
        name: tuple(stages) for name, stages in registry.items()
        if all(stage in handlers for stage in stages)
    }
    unavailable = {
        name: [stage for stage in stages if stage not in handlers]
        for name, stages in registry.items()
        if any(stage not in handlers for stage in stages)
    }
    seed_used, order = _order_scenarios(applicable, seed)
    receipt["seed"] = seed_used
    receipt["scenario_order"] = order
    receipt["unavailable_scenarios"] = unavailable
    if max_scenarios is not None:
        order = order[:max_scenarios]

    for scenario_name in order:
        path = applicable[scenario_name]
        attempt = {"scenario": scenario_name, "path": list(path), "stages": [], "status": "unresolved"}
        run_context = {**context, "scenario": scenario_name, "node_results": {}}
        failed = False
        for stage in path:
            try:
                result = _invoke(handlers[stage], run_context, stage)
            except Exception as exc:
                result = {"node": stage, "status": "failed",
                          "error": f"{type(exc).__name__}: {exc}"}
            attempt["stages"].append(result)
            run_context["node_results"][stage] = result
            if result.get("status") in _FAILED or result.get("status") not in (_CONTRIBUTED | {"not_applicable"}):
                attempt["failure"] = {
                    "stage": stage,
                    "reason": result.get("reason") or result.get("error") or result.get("status"),
                }
                failed = True
                break
        if not failed:
            run_context["scenario_results"] = dict(run_context["node_results"])
            try:
                verification = _invoke(verify, run_context, "verify")
            except Exception as exc:
                verification = {"node": "verify", "status": "failed",
                                "error": f"{type(exc).__name__}: {exc}"}
            attempt["verification"] = verification
            if verification.get("passed") is True:
                attempt["status"] = "verified"
                receipt["accepted_scenario"] = scenario_name
                receipt["status"] = _verification_status(verification)
                receipt["result"] = verification.get("result")
                receipt["verification"] = verification
                receipt["scenario_attempts"].append(attempt)
                break
            attempt["failure"] = {
                "stage": "verify",
                "reason": verification.get("reason") or "independent verification did not pass",
            }
            receipt["verification"] = verification
        receipt["scenario_attempts"].append(attempt)

    if receipt["accepted_scenario"] is None:
        receipt.update(
            status="unresolved",
            reason="no applicable scenario produced a result that passed independent verification",
        )
    receipt["elapsed_seconds"] = max(0.0, time.monotonic() - started)
    return receipt

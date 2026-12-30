"""Native specialist adapters for the mathematical meta-node.

The adapters preserve native receipts and statuses. They do not turn an
approximate, incomplete, refuted, or unsupported result into an exact answer.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Callable


def _envelope(node: str, native: Mapping[str, Any], *, contributed: bool,
              verification_strength: str = "none") -> dict:
    status = "contributed" if contributed else "failed"
    native_status = native.get("answer_status") or native.get("status") or "unknown"
    return {
        "node": node,
        "status": status,
        "native_status": native_status,
        "result": dict(native),
        "verification_strength": verification_strength,
        "evidence_refs": list(native.get("answer_evidence") or []),
        "assumptions": [],
        "limitations": [],
    }


def math_handler(app, message: str, problem: str, *, options=None, strict=False) -> Callable:
    """Create a Math adapter using the existing guarded and independently checked API."""
    def run(context: dict) -> dict:
        from cpu_llm.math_node import execute_math
        native = execute_math(app, message, problem, options=options, strict=strict)
        status = native.get("answer_status") or native.get("status")
        if status == "computed":
            return _envelope("math", native, contributed=True, verification_strength="exact")
        if status == "computed_approximate":
            return _envelope("math", native, contributed=True, verification_strength="approximate")
        if status in {"unsupported", "needs_clarification"}:
            result = _envelope("math", native, contributed=False)
            result["status"] = "not_applicable"
            return result
        return _envelope("math", native, contributed=False)
    return run


def derive_handler(app, message: str, problem: str, *, options=None, strict=False) -> Callable:
    """Create a Derive adapter, preserving proofs, refutations, and incomplete states."""
    def run(context: dict) -> dict:
        from cpu_llm.derive_node import execute_derive
        native = execute_derive(app, message, problem, options=options, strict=strict)
        status = native.get("answer_status") or native.get("status")
        receipt = native.get("derive") or {}
        strength = "exact" if receipt.get("final_check") == "exact" else (
            "approximate" if receipt.get("final_check") else "none"
        )
        if status == "computed":
            return _envelope("derive", native, contributed=True, verification_strength=strength)
        if status == "computed_approximate":
            return _envelope("derive", native, contributed=True, verification_strength="approximate")
        if status == "contradicted" or receipt.get("status") == "refuted":
            # A checked counterexample is a useful contribution, not an adapter crash.
            result = _envelope("derive", native, contributed=True, verification_strength=strength)
            result["contribution_kind"] = "refutation"
            return result
        if status in {"unsupported", "needs_clarification"}:
            result = _envelope("derive", native, contributed=False)
            result["status"] = "not_applicable"
            return result
        return _envelope("derive", native, contributed=False)
    return run


def guarded_specialist_handler(node: str, invoke: Callable, *, accepted_native_statuses=(),
                               not_applicable_statuses=()) -> Callable:
    """Wrap a real specialist call without discarding its native result semantics.

    Used for SUN and discovery adapters once their authenticated context and
    authorized snapshot dependencies are supplied by the caller.
    """
    def run(context: dict) -> dict:
        native = invoke(context)
        if not isinstance(native, Mapping):
            return {"node": node, "status": "failed", "native_status": "invalid_result",
                    "error": "specialist returned a non-mapping result"}
        native = dict(native)
        native_status = native.get("status") or native.get("answer_status") or "unknown"
        if native_status in accepted_native_statuses:
            return _envelope(node, native, contributed=True,
                             verification_strength=native.get("verification_strength", "none"))
        if native_status in not_applicable_statuses:
            result = _envelope(node, native, contributed=False)
            result["status"] = "not_applicable"
            return result
        return _envelope(node, native, contributed=False)
    return run

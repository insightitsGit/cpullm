"""Bounded reasoning-rotation controller.

Composes the engine's EXISTING capabilities into a fallback/rotation loop:
  * meta-classifier  (cpu_llm.classifier.specialist_plan / math_trigger / inference_prompt) -- plans the order
  * the 18 reasoning nodes  (app.reason_about -> logic / uncertainty / structural panel, incl. deductive & abductive)
  * math node  (app.ask(text, compute=True)) -- exact arithmetic / equation checking
  * derive node  (cpu_llm.derive_node.derive) -- symbolic identity proof / refutation

When one capability hits a WALL (cannot settle the sub-problem) the controller ROTATES to the next
applicable capability. Rotation is HARD-BOUNDED by ``limits.max_steps`` (no unbounded recursion) and every
step is logged to a trace for inspection and learning. Advisory only: nothing is promoted or indexed; every
verdict is an UNVERIFIED_HYPOTHESIS.

This settles *sub-problems* with whichever node can, or reports honestly that none could. It does not and
cannot break the ECDLP -- composing bounded tools never lowers that problem's complexity class.

A problem is a dict:
  {"kind": "arithmetic", "text": "2**256 - 2**32 - 977", "expect": "<optional str>"}
  {"kind": "identity",   "text": "Show (a + r*d) - (b + r*d) = a - b"}
  {"kind": "claim",      "subject": "...", "relation": "enables", "object": "...", "premises": [...]}
  {"kind": "question",   "text": "..."}
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field, asdict


SCHEMA = "reasoning-rotation-v1"

# reason_about consensus thresholds (mirror cpu_llm.reasoning.aggregate)
PANEL_HIGH = 0.70
PANEL_LOW = 0.35

# capability order per problem kind (first applicable, rotate on a wall)
PLANS = {
    "arithmetic": ["math", "derive", "reason_panel"],
    "identity": ["derive", "math", "reason_panel"],
    "claim": ["reason_panel", "derive", "math"],
    "question": ["reason_panel", "math", "derive"],
}


@dataclass
class RotationLimits:
    max_steps: int = 8            # hard ceiling on capability attempts (bounds rotation)
    allow_reframe_retry: bool = True   # at most one reframe pass if nothing settled


@dataclass
class Step:
    index: int
    capability: str
    status: str
    settled: bool
    direction: str | None = None      # supported | against | None
    value: str | None = None
    detail: str | None = None
    applied_nodes: list = field(default_factory=list)
    elapsed_ms: float | None = None


def _classify(message):
    """Meta-classifier planning signal (logged; does not itself solve)."""
    from cpu_llm import classifier
    try:
        plan = classifier.specialist_plan(message)
        math_hit = bool(classifier.math_trigger(message))
        return dict(candidates=plan.get("candidates"), primary=plan.get("primary_candidate"),
                    math_trigger=math_hit)
    except Exception as exc:  # noqa: BLE001
        return dict(error=str(exc)[:160])


# ---- capability adapters: each returns (status, settled, direction, value, detail, applied_nodes) ----

_MATH_SETTLED = {"computed", "computed_approximate", "answered", "evidence_quote", "derived_inference"}


def _cap_math(app, problem):
    text = problem.get("text") or ""
    reply = app.ask(f"Calculate {text}" if problem.get("kind") == "arithmetic" else text, compute=True)
    status = reply.get("answer_status")
    math = reply.get("math") or {}
    answer = str(math.get("answer", ""))[:160] if math else None
    settled = status in _MATH_SETTLED and answer not in (None, "")
    return status, settled, None, answer, (math.get("verification") or {}).get("method"), []


def _cap_derive(problem):
    from cpu_llm.derive_node import derive
    text = problem.get("text") or ""
    # derive proves identities; map a claim/arith into a show-form only when the caller gave one
    r = derive(text)
    status = r.get("status")
    if status in ("derived", "derived_approximate"):
        return status, True, "supported", "identity holds", str(r.get("reason"))[:160], []
    if status == "refuted":
        return status, True, "against", "identity refuted", str(r.get("reason"))[:160], []
    return status, False, None, None, str(r.get("reason"))[:160], []


def _cap_reason_panel(app, problem):
    s, rel, o = problem.get("subject"), problem.get("relation"), problem.get("object")
    if not (s and rel and o):
        return "not_applicable", False, None, None, "needs a (subject, relation, object) claim", []
    ev = app.reason_about(s, rel, o, premises=problem.get("premises") or ())
    consensus = ev.get("consensus")
    conflict = bool(ev.get("conflict"))
    applied = [n.get("node") for n in (ev.get("applied") or [])] if isinstance(ev.get("applied"), list) else \
        (ev.get("applied") or [])
    if consensus is None or not applied:
        return "no_applicable_nodes", False, None, None, ev.get("consensus_note"), applied
    if conflict:
        return "conflict", False, None, f"consensus={consensus}", ev.get("rationale"), applied
    if consensus >= PANEL_HIGH:
        return "answered", True, "supported", f"consensus={consensus}", ev.get("rationale"), applied
    if consensus <= PANEL_LOW:
        return "answered", True, "against", f"consensus={consensus}", ev.get("rationale"), applied
    return "inconclusive", False, None, f"consensus={consensus}", ev.get("rationale"), applied


def _run_capability(cap, app, problem):
    started = time.perf_counter()
    try:
        if cap == "math":
            status, settled, direction, value, detail, nodes = _cap_math(app, problem)
        elif cap == "derive":
            status, settled, direction, value, detail, nodes = _cap_derive(problem)
        elif cap == "reason_panel":
            status, settled, direction, value, detail, nodes = _cap_reason_panel(app, problem)
        else:
            status, settled, direction, value, detail, nodes = "unknown_capability", False, None, None, cap, []
    except Exception as exc:  # noqa: BLE001
        status, settled, direction, value, detail, nodes = "error", False, None, None, str(exc)[:200], []
    elapsed = round((time.perf_counter() - started) * 1000, 2)
    return status, settled, direction, value, detail, nodes, elapsed


def run(problem, app, *, limits=None):
    """Rotate capabilities until one settles the problem or the bounded plan is exhausted."""
    limits = limits or RotationLimits()
    kind = problem.get("kind", "question")
    plan = list(PLANS.get(kind, PLANS["question"]))
    classify = _classify(problem.get("text") or problem.get("object") or "")

    trace, settled_step, idx = [], None, 0
    for cap in plan:
        if idx >= limits.max_steps:
            break
        status, settled, direction, value, detail, nodes, ms = _run_capability(cap, app, problem)
        step = Step(index=idx, capability=cap, status=status, settled=settled, direction=direction,
                    value=value, detail=detail, applied_nodes=nodes, elapsed_ms=ms)
        trace.append(step)
        idx += 1
        if settled:
            settled_step = step
            break

    # bounded reframe retry: if a claim never settled, try its reason-panel once more with context
    if settled_step is None and limits.allow_reframe_retry and kind == "claim" and idx < limits.max_steps:
        s, rel, o = problem.get("subject"), problem.get("relation"), problem.get("object")
        started = time.perf_counter()
        try:
            ev = app.reason_about(s, rel, o, premises=problem.get("premises") or (), context=True)
            consensus = ev.get("consensus")
            conflict = bool(ev.get("conflict"))
            settled = consensus is not None and not conflict and (consensus >= PANEL_HIGH or consensus <= PANEL_LOW)
            direction = ("supported" if (consensus or 0) >= PANEL_HIGH else "against") if settled else None
            step = Step(index=idx, capability="reason_panel+context", status=("answered" if settled else "inconclusive"),
                        settled=settled, direction=direction, value=f"consensus={consensus}",
                        detail=ev.get("rationale"), elapsed_ms=round((time.perf_counter() - started) * 1000, 2))
            trace.append(step)
            if settled:
                settled_step = step
        except Exception:  # noqa: BLE001
            pass

    verdict = dict(
        settled=settled_step is not None,
        settled_by=settled_step.capability if settled_step else None,
        direction=settled_step.direction if settled_step else None,
        value=settled_step.value if settled_step else None,
        wall="every applicable capability hit a wall" if settled_step is None else None,
    )
    return dict(schema=SCHEMA, claim_status="UNVERIFIED_HYPOTHESIS", promotion="blocked", index_write=False,
                problem={k: v for k, v in problem.items() if k != "premises"},
                classify=classify, limits=asdict(limits), verdict=verdict,
                steps=len(trace), trace=[asdict(s) for s in trace])

"""Bounded reasoning-rotation controller.

Composes the engine's EXISTING capabilities into a fallback/rotation loop:
  * meta-classifier  (cpu_llm.classifier) -- plans the order
  * the 18 reasoning nodes  (app.reason_about -> logic / uncertainty / structural panel, incl. deductive & abductive)
  * path_check  (cpu_llm.frontier.build_graph) -- is there a grounded forward path subject -> object in the KB?
  * math node  (app.ask(text, compute=True)) -- exact arithmetic / equation checking
  * derive node  (cpu_llm.derive_node.derive) -- symbolic identity proof / refutation
  * llm_assist  (optional, last resort) -- an LLM contributor that REFRAMES a stuck sub-problem into a form a
    deterministic node can settle. Its suggestion is always re-verified deterministically; it never produces
    the final verdict (the LLM is a contributor, not the authority; deterministic controls are not overridden
    by model responses).

When one capability hits a WALL the controller ROTATES to the next. Rotation is HARD-BOUNDED
(``limits.max_steps`` and ``limits.max_llm_assists``) so there is no unbounded recursion, and every step is
logged. Advisory only: nothing is promoted or indexed; every verdict is an UNVERIFIED_HYPOTHESIS.

This settles *sub-problems* or reports honestly that none could. It does not and cannot break the ECDLP.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field, asdict


SCHEMA = "reasoning-rotation-v2"

PANEL_HIGH = 0.70
PANEL_LOW = 0.35

# deterministic capability order per kind; llm_assist is appended by run() as the final fallback.
PLANS = {
    "arithmetic": ["math", "derive", "reason_panel"],
    "identity": ["derive", "math", "reason_panel"],
    "claim": ["reason_panel", "path_check", "derive", "math"],
    "question": ["reason_panel", "math", "derive"],
}

# LLM actions that produce a reframed problem to re-verify deterministically; "give_up" does not.
_RESOLVE_ACTIONS = {"reframe", "counter_evidence", "decompose"}


@dataclass
class RotationLimits:
    max_steps: int = 8               # ceiling on deterministic capability attempts per problem
    max_llm_assists: int = 1         # ceiling on LLM reframe rounds (fallback-of-the-fallback depth)
    allow_reframe_retry: bool = True


@dataclass
class Step:
    index: int
    capability: str
    status: str
    settled: bool
    direction: str | None = None
    value: str | None = None
    detail: str | None = None
    applied_nodes: list = field(default_factory=list)
    elapsed_ms: float | None = None


def _classify(message):
    from cpu_llm import classifier
    try:
        plan = classifier.specialist_plan(message)
        return dict(candidates=plan.get("candidates"), primary=plan.get("primary_candidate"),
                    math_trigger=bool(classifier.math_trigger(message)))
    except Exception as exc:  # noqa: BLE001
        return dict(error=str(exc)[:160])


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
    r = derive(problem.get("text") or "")
    status = r.get("status")
    if status in ("derived", "derived_approximate"):
        return status, True, "supported", "identity holds", str(r.get("reason"))[:160], []
    if status == "refuted":
        return status, True, "against", "identity refuted", str(r.get("reason"))[:160], []
    return status, False, None, None, str(r.get("reason"))[:160], []


def _cap_reason_panel(app, problem, *, context=False):
    s, rel, o = problem.get("subject"), problem.get("relation"), problem.get("object")
    if not (s and rel and o):
        return "not_applicable", False, None, None, "needs a (subject, relation, object) claim", []
    ev = app.reason_about(s, rel, o, premises=problem.get("premises") or (), context=context)
    consensus, conflict = ev.get("consensus"), bool(ev.get("conflict"))
    raw = ev.get("applied")
    if isinstance(raw, list):
        applied = [n.get("node") if isinstance(n, dict) else n for n in raw]
    else:
        applied = raw  # aggregate reports an int count
    has_nodes = bool(applied)
    if consensus is None or not has_nodes:
        return "no_applicable_nodes", False, None, None, ev.get("consensus_note"), applied
    if conflict:
        return "conflict", False, None, f"consensus={consensus}", ev.get("rationale"), applied
    if consensus >= PANEL_HIGH:
        return "answered", True, "supported", f"consensus={consensus}", ev.get("rationale"), applied
    if consensus <= PANEL_LOW:
        return "answered", True, "against", f"consensus={consensus}", ev.get("rationale"), applied
    return "inconclusive", False, None, f"consensus={consensus}", ev.get("rationale"), applied


def _cap_path_check(context, problem):
    """Grounded check: is object forward-reachable from subject in the KB relation graph?

    Forward reachability (BFS over non-hedged forward edges), so a mid-chain subject still counts. A reachable
    object settles the mechanism claim 'supported' with the grounded chain; an unreachable one settles it
    'against' as unsupported-by-KB (no grounded mechanism), not as a proof of impossibility.
    """
    from collections import deque
    graph = (context or {}).get("graph")
    if graph is None:
        return "no_graph", False, None, None, "no KB graph supplied", []
    adj, term_key = graph["adj"], graph["term_key"]
    s, o = problem.get("subject"), problem.get("object")
    if not (s and o):
        return "not_applicable", False, None, None, "needs subject and object", []
    sk, ok = term_key(s), term_key(o)
    seen, parent, dq, found = {sk}, {}, deque([sk]), (sk == ok)
    while dq and not found:
        cur = dq.popleft()
        for e in adj.get(cur, []):
            nk = e["to"]
            if nk not in seen:
                seen.add(nk)
                parent[nk] = (cur, e)
                if nk == ok:
                    found = True
                    break
                dq.append(nk)
    if found and ok in parent:
        labels, node = [], ok
        while node != sk:
            cur, e = parent[node]
            labels.append(e["object"])
            node = cur
        chain = "  ->  ".join([s] + list(reversed(labels)))
        return "answered", True, "supported", chain, "grounded forward path in KB", []
    if found:  # subject == object edge case
        return "answered", True, "supported", s, "trivial", []
    return "answered", True, "against", f"{o!r} not reachable from {s!r}", \
        "no grounded mechanism path in KB (unsupported)", []


def _run_capability(cap, app, problem, context):
    started = time.perf_counter()
    try:
        if cap == "math":
            r = _cap_math(app, problem)
        elif cap == "derive":
            r = _cap_derive(problem)
        elif cap == "reason_panel":
            r = _cap_reason_panel(app, problem)
        elif cap == "path_check":
            r = _cap_path_check(context, problem)
        else:
            r = ("unknown_capability", False, None, None, cap, [])
    except Exception as exc:  # noqa: BLE001
        r = ("error", False, None, None, str(exc)[:200], [])
    status, settled, direction, value, detail, nodes = r
    return status, settled, direction, value, detail, nodes, round((time.perf_counter() - started) * 1000, 2)


def _assist_request(problem, trace):
    """A structured, provenance-safe prompt for the LLM contributor. No credentials, no secrets."""
    return dict(
        problem={k: v for k, v in problem.items() if k != "premises"},
        walls=[dict(capability=s.capability, status=s.status, detail=s.detail) for s in trace],
        instruction=(
            "Every deterministic node hit a wall on this sub-problem. As an advisory contributor (NOT the "
            "authority), propose ONE reframing into a form a deterministic node can settle: an 'identity' "
            "(text 'Show A = B') for the derive node, an 'arithmetic' (text expression) for the math node, or "
            "a 'claim' (subject/relation/object) for path_check or the reason panel. Return "
            "{action, reframe, rationale}. action in {reframe, counter_evidence, decompose, give_up}. Your "
            "reframing WILL be re-verified deterministically and can never be the final verdict."),
    )


def run(problem, app, *, context=None, llm_fn=None, limits=None, _llm_budget=None):
    """Rotate capabilities until one settles the problem or the bounded plan (and optional LLM) is exhausted."""
    limits = limits or RotationLimits()
    if _llm_budget is None:
        _llm_budget = limits.max_llm_assists
    kind = problem.get("kind", "question")
    plan = list(PLANS.get(kind, PLANS["question"]))

    trace, settled_step, idx = [], None, 0
    for cap in plan:
        if idx >= limits.max_steps:
            break
        status, settled, direction, value, detail, nodes, ms = _run_capability(cap, app, problem, context)
        step = Step(idx, cap, status, settled, direction, value, detail, nodes, ms)
        trace.append(step)
        idx += 1
        if settled:
            settled_step = step
            break

    assist = None
    # Last resort: the LLM contributor reframes the stuck problem; the reframing is re-verified below.
    if settled_step is None and llm_fn is not None and _llm_budget > 0:
        req = _assist_request(problem, trace)
        try:
            suggestion = llm_fn(req) or {}
        except Exception as exc:  # noqa: BLE001
            suggestion = {"action": "error", "rationale": str(exc)[:160]}
        action = suggestion.get("action")
        reframe = suggestion.get("reframe")
        trace.append(Step(idx, "llm_assist", action or "none", False, None,
                          (reframe or {}).get("text") or _triple(reframe), str(suggestion.get("rationale"))[:200]))
        idx += 1
        assist = dict(action=action, rationale=suggestion.get("rationale"), reframe=reframe)
        if action in _RESOLVE_ACTIONS and reframe:
            sub = run(reframe, app, context=context, llm_fn=llm_fn, limits=limits, _llm_budget=_llm_budget - 1)
            for sd in sub["trace"]:
                fields = {f: sd.get(f) for f in Step.__dataclass_fields__}
                fields["index"] = len(trace)
                fields["capability"] = "↳ " + str(fields.get("capability"))
                trace.append(Step(**fields))
            if sub["verdict"]["settled"]:
                settled_step = Step(len(trace), "llm→" + str(sub["verdict"]["settled_by"]),
                                    "answered", True, sub["verdict"]["direction"], sub["verdict"]["value"],
                                    "reframed by LLM, verified deterministically")

    verdict = dict(
        settled=settled_step is not None,
        settled_by=settled_step.capability if settled_step else None,
        direction=settled_step.direction if settled_step else None,
        value=settled_step.value if settled_step else None,
        assisted_by_llm=bool(assist and settled_step and settled_step.capability.startswith("llm→")),
        wall=None if settled_step else "every applicable capability (and the LLM fallback) hit a wall",
    )
    return dict(schema=SCHEMA, claim_status="UNVERIFIED_HYPOTHESIS", promotion="blocked", index_write=False,
                problem={k: v for k, v in problem.items() if k != "premises"},
                classify=_classify(problem.get("text") or problem.get("object") or ""),
                limits=asdict(limits), llm_assist=assist, verdict=verdict,
                steps=len(trace), trace=[asdict(s) for s in trace])


def _triple(reframe):
    if not reframe:
        return None
    if reframe.get("subject"):
        return f"{reframe['subject']} -{reframe.get('relation')}-> {reframe.get('object')}"
    return None

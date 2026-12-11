"""Combine reasoning-node readings by a DYNAMIC, GATED logical order instead of the flat average in
``cpu_llm.reasoning.aggregate``.

``aggregate`` averages every applied node and raises ``conflict`` whenever a high and a low reading coexist.
For a relational claim that is unavoidable -- the "form" nodes read high on the shape "X relates to Y" while
the mechanism nodes read low when no chain exists -- so it reports perpetual conflict and decides nothing.

Those nodes are not peers answering one question. Some establish whether a grounded chain exists (a
precondition); some test whether it is defeated by opposing evidence; the rest only corroborate a chain that
is already established. So we run them in that dependency order and combine them with logic, not arithmetic:

    GATE   (deductive, evidential, abductive)      -- is there a real, grounded chain?       [AND / min]
    DEFEAT (argumentation, nonmonotonic)           -- is it defeated by opposing evidence?   [veto]
    SUPPORT(causal, compositional, inductive,      -- how well is the chain corroborated?    [weighted mean,
            analogical, fuzzy, probabilistic,          counted only once the gate passes]
            possibilistic)
    CONTEXT(modal, temporal, spatial, case_based,  -- qualifiers, reported, never decisive
            rough_set, counterfactual)

Disagreement across stages is resolved by precedence (a failed gate or a veto wins), so the output carries a
single coherent verdict and NO ``conflict`` flag. It invents nothing: it only orders and gates the readings
the nodes returned, and every verdict is an ``UNVERIFIED_HYPOTHESIS``.
"""
from __future__ import annotations

from typing import Any, Mapping, Sequence

HIGH = 0.70
LOW = 0.35

GATE = ("deductive", "evidential", "abductive")
DEFEAT = ("argumentation", "nonmonotonic")
SUPPORT = ("causal", "compositional", "inductive", "analogical", "fuzzy", "probabilistic", "possibilistic")
CONTEXT = ("modal", "temporal", "spatial", "case_based", "rough_set", "counterfactual")


def _mean(xs):
    xs = [x for x in xs if x is not None]
    return round(sum(xs) / len(xs), 4) if xs else None


def readings_to_values(nodes: Sequence[Mapping[str, Any]]) -> dict[str, float]:
    """Pull {node_name: value} from a reasoning_panel ``nodes`` list (applied nodes only)."""
    return {n["node"]: float(n["value"]) for n in nodes
            if n.get("status") == "applied" and n.get("value") is not None}


def combine_dynamic(node_values: Mapping[str, float], *, chain_present=None, contested=False) -> dict[str, Any]:
    """``node_values``: {node_name: reading in [0,1]}. Returns a gated, conflict-free verdict + the order taken.

    ``contested`` (chain-aware, optional): the chain is grounded and not directly defeated, but a known defense
    undermines a step on the path -- a real caveat (a mitigation exists), but the claim still holds when its
    precondition does, so it is a verdict of its own between ``supported`` and ``against``.
    """
    v = {k: float(x) for k, x in node_values.items() if x is not None}

    gate_vals = [v[n] for n in GATE if n in v]
    gate = min(gate_vals) if gate_vals else None
    if chain_present is not None:
        gate = max(gate or 0.0, HIGH) if chain_present else min(gate if gate is not None else 1.0, LOW)

    defeat_vals = [v[n] for n in DEFEAT if n in v]
    vetoed = any(x <= LOW for x in defeat_vals)
    defeated_by = [n for n in DEFEAT if n in v and v[n] <= LOW]

    support = _mean([v[n] for n in SUPPORT if n in v])
    gate_pass = gate is not None and gate >= HIGH

    order, trace = ["GATE"], []
    if gate is None:
        trace.append("gate: no grounding node applied")
    elif gate_pass:
        trace.append(f"gate PASS ({gate:.2f}): a grounded chain is present")
    else:
        trace.append(f"gate FAIL ({gate:.2f}): no grounded chain -> support describes form only")
    order.append("DEFEAT")
    if vetoed:
        trace.append(f"defeat VETO: {', '.join(defeated_by)} fired")
    elif defeat_vals:
        trace.append("defeat clear: no defeater fired")
    if gate_pass and not vetoed:
        order.append("SUPPORT")
        trace.append(f"support {support:.2f}" if support is not None else "support: none applied")
    order.append("CONTEXT")

    if vetoed:
        verdict, why = "against", "defeated by opposing evidence (" + ", ".join(defeated_by) + ")"
    elif not gate_pass:
        verdict, why = "against", "no grounded chain to support the claim"
    elif bool(contested) and (support is not None and support >= HIGH):
        verdict, why = "contested", "grounded and corroborated, but a defense undermines a node on the path"
    elif support is not None and support >= HIGH:
        verdict, why = "supported", "grounded chain, not defeated, corroborated by the support family"
    elif support is not None and support <= LOW:
        verdict, why = "inconclusive", "grounded and not defeated, but weakly corroborated"
    else:
        verdict, why = "inconclusive", "grounded and not defeated, moderate corroboration"

    return dict(
        schema="dynamic-logic-v1", claim_status="UNVERIFIED_HYPOTHESIS",
        verdict=verdict, why=why, conflict=False, order=order, trace=trace,
        gate=gate, gate_pass=gate_pass, vetoed=vetoed, defeated_by=defeated_by,
        support=support, contested=bool(contested),
        context={n: v[n] for n in CONTEXT if n in v},
    )

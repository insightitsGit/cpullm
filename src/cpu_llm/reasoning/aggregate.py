"""Aggregate a set of reasoning-node readings into a grouped, conflict-aware summary.

Every surface that consumes the nodes (the recovery pass, the synthesis panel, the router, and the public
``ask(reasoning=…)`` option) shares this, so they all report the same way: readings grouped by reasoning
*family*, explicit disagreement between modes, and one short rationale. It never invents a reading — it only
summarises what the nodes returned — and it carries no verdict of truth: every input is an
``UNVERIFIED_HYPOTHESIS`` and the output is a display aid, not a probability.
"""
from __future__ import annotations

from typing import Any, Mapping, Sequence

# the eighteen nodes grouped by the kind of reasoning they do
FAMILIES: dict[str, set[str]] = {
    "logic": {"deductive", "nonmonotonic", "argumentation", "modal", "compositional"},
    "uncertainty": {"probabilistic", "fuzzy", "possibilistic", "evidential", "inductive", "abductive"},
    "structural": {"causal", "counterfactual", "analogical", "case_based", "rough_set"},
    "geometric": {"temporal", "spatial"},
}
_FAMILY_OF = {node: family for family, nodes in FAMILIES.items() for node in nodes}

HIGH = 0.70          # a reading at or above this supports the claim
LOW = 0.35           # a reading at or below this tells against it
CONFLICT_SPREAD = 0.40   # applied readings spanning more than this disagree


def family_of(node: str) -> str:
    return _FAMILY_OF.get(node, "other")


def _mean(values: Sequence[float]) -> float | None:
    return round(sum(values) / len(values), 4) if values else None


def aggregate(nodes: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Summarise per-node readings. ``nodes`` are reading dicts with ``node``, ``status`` and ``value``."""
    applied = [n for n in nodes if n.get("status") == "applied" and n.get("value") is not None]

    by_family: dict[str, Any] = {}
    for family in FAMILIES:
        vals = [float(n["value"]) for n in applied if family_of(n["node"]) == family]
        if vals:
            by_family[family] = dict(mean=_mean(vals), n=len(vals))

    values = [float(n["value"]) for n in applied]
    high = sorted((n["node"] for n in applied if float(n["value"]) >= HIGH))
    low = sorted((n["node"] for n in applied if float(n["value"]) <= LOW))
    spread = round(max(values) - min(values), 4) if values else 0.0
    conflict = bool(high and low and spread > CONFLICT_SPREAD)

    rationale = _rationale(applied, high, low, conflict, by_family)
    return dict(consensus=_mean(values), by_family=by_family, applied=len(applied),
                support={"high": high, "low": low, "spread": spread},
                conflict=conflict, rationale=rationale,
                consensus_note="mean of applicable modes; a display aid, not a probability of truth")


def _rationale(applied, high, low, conflict, by_family) -> str:
    if not applied:
        return "No reasoning mode applied to this claim."
    parts = []
    if high:
        parts.append("supported by " + ", ".join(high))
    if low:
        parts.append(("but weak on " if high else "weak on ") + ", ".join(low))
    if conflict:
        parts.append("the modes disagree (strong support and strong doubt coexist), so treat with caution")
    elif high and not low:
        parts.append("the applicable modes agree")
    fam = ", ".join(f"{f} {v['mean']:.2f}" for f, v in by_family.items())
    if fam:
        parts.append(f"by family: {fam}")
    return "; ".join(parts) + "."

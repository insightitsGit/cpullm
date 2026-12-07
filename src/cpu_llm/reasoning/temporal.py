"""Node 15 — temporal reasoning. Math: Allen's interval algebra and linear temporal logic.

decide: two modes of query.
  * an Allen relation between two intervals (before, meets, overlaps, during, starts, finishes, equal, and
    their inverses), from the endpoints;
  * a simple LTL check over a boolean trace: ``always`` (G), ``eventually`` (F), ``never``.
embed:  order events by a scalar time coordinate and return the ordering.
"""
from __future__ import annotations

from cpu_llm.reasoning.base import ReasoningNode, ReasoningResult


def allen_relation(a, b):
    (a1, a2), (b1, b2) = a, b
    if a2 < b1: return "before"
    if a2 == b1: return "meets"
    if a1 > b2: return "after"
    if a1 == b2: return "met_by"
    if a1 == b1 and a2 == b2: return "equal"
    if a1 < b1 and a2 > b2: return "contains"
    if a1 > b1 and a2 < b2: return "during"
    if a1 == b1: return "starts" if a2 < b2 else "started_by"
    if a2 == b2: return "finishes" if a1 > b1 else "finished_by"
    if a1 < b1 < a2 < b2: return "overlaps"
    if b1 < a1 < b2 < a2: return "overlapped_by"
    return "undefined"


class TemporalNode(ReasoningNode):
    name = "temporal"
    math = "Allen interval algebra, linear temporal logic"
    supports = ("decide", "embed")

    def decide(self, *, interval_a=None, interval_b=None, trace=None, operator="eventually", **_) -> ReasoningResult:
        """Interval relation when two intervals are given; else an LTL operator over a boolean ``trace``."""
        if interval_a is not None and interval_b is not None:
            relation = allen_relation(tuple(interval_a), tuple(interval_b))
            return self.result("decide", 1.0, f"allen:{relation}", detail=dict(relation=relation))
        trace = [bool(x) for x in (trace or [])]
        if operator == "always":
            value, holds = (sum(trace) / len(trace) if trace else 0.0), all(trace)
        elif operator == "never":
            value, holds = (1.0 - (sum(trace) / len(trace)) if trace else 1.0), not any(trace)
        else:                                   # eventually
            value, holds = (1.0 if any(trace) else 0.0), any(trace)
        return self.result("decide", value, f"ltl:{operator}", detail=dict(operator=operator, holds=holds))

    def embed(self, *, events, times, **_):
        """Order events by their scalar time coordinate; return the sorted (event, time) list."""
        return sorted(zip(events, [float(t) for t in times]), key=lambda item: item[1])

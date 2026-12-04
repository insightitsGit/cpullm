"""Node 1 — fuzzy-logic reasoning. Math: fuzzy set theory (membership functions, t-norms).

decide: aggregate membership degrees with a fuzzy-AND (product/minimum t-norm) or fuzzy-OR (s-norm).
embed:  map raw signals (e.g. encoder cosines) into fuzzy membership degrees via the linear ramp.

The applied conceptual-recovery pipeline lives in :func:`cpu_llm.fuzzy_recovery.fuzzy_conceptual_recovery`
and is reachable here as :meth:`FuzzyNode.recover`. This module holds no new fuzzy maths: it reuses the
membership and t-norm already defined there, so there is one source of truth.
"""
from __future__ import annotations

from cpu_llm.fuzzy_recovery import DEFAULT_THETA, _tnorm, fuzzy_conceptual_recovery, membership
from cpu_llm.reasoning.base import ReasoningNode, ReasoningResult


class FuzzyNode(ReasoningNode):
    name = "fuzzy"
    math = "fuzzy set theory: membership functions, t-norms"
    supports = ("decide", "embed")

    def embed(self, *, signals, theta: float = DEFAULT_THETA, **_):
        """Map raw similarity/evidence signals in [-1, 1] into fuzzy membership degrees in [0, 1]."""
        return [membership(float(s), theta) for s in signals]

    def decide(self, *, degrees, connective: str = "and", tnorm: str = "product", **_) -> ReasoningResult:
        """Aggregate membership degrees. ``and`` uses the t-norm; ``or`` uses its dual s-norm."""
        values = [max(0.0, min(1.0, float(d))) for d in degrees]
        if connective == "or":
            value = 1.0 - _tnorm([1.0 - d for d in values], tnorm)
            label = "fuzzy-OR"
        else:
            value = _tnorm(values, tnorm)
            label = "fuzzy-AND"
        return self.result("decide", value, label, detail=dict(connective=connective, tnorm=tnorm, degrees=values))

    def recover(self, topic, rows, encode, **options) -> dict:
        """The applied generic-conceptual recovery pass over an authorized snapshot (advisory, no writes)."""
        return fuzzy_conceptual_recovery(topic, rows, encode, **options)

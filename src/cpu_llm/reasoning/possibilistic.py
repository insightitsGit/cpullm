"""Node 18 — possibilistic reasoning. Math: possibility theory (Zadeh, Dubois-Prade).

decide: from a possibility distribution pi over the outcomes, compute the possibility of an event
        Pi(A) = max over A of pi, and its necessity N(A) = 1 - Pi(not A). The value is the necessity (the
        cautious measure); possibility is in the detail. Possibility theory is the qualitative sibling of fuzzy
        logic: it grades how unsurprising an outcome is, not its probability.
embed:  a possibility distribution from similarities, normalised so the most similar outcome has pi = 1.
"""
from __future__ import annotations

from cpu_llm.reasoning.base import ReasoningNode, ReasoningResult


class PossibilisticNode(ReasoningNode):
    name = "possibilistic"
    math = "possibility theory: possibility/necessity measures"
    supports = ("decide", "embed")

    def decide(self, *, distribution, event, **_) -> ReasoningResult:
        """``distribution`` maps outcome -> possibility in [0,1]; ``event`` is a collection of outcomes."""
        event = set(event)
        pi_event = max((v for k, v in distribution.items() if k in event), default=0.0)
        pi_complement = max((v for k, v in distribution.items() if k not in event), default=0.0)
        necessity = 1.0 - pi_complement
        return self.result("decide", necessity, "necessity",
                           detail=dict(possibility=round(pi_event, 4), necessity=round(necessity, 4)))

    def embed(self, *, similarities, labels=None, **_):
        """Possibility distribution: pi = similarity scaled so the maximum is 1 (relative possibility)."""
        sims = [max(0.0, float(s)) for s in similarities]
        labels = list(labels) if labels is not None else list(range(len(sims)))
        peak = max(sims) if sims else 0.0
        return {labels[i]: (sims[i] / peak if peak else 0.0) for i in range(len(sims))}

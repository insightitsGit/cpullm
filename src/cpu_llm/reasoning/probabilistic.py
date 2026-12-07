"""Node 2 — probabilistic / Bayesian reasoning. Math: probability theory, Bayes' rule.

decide: posterior P(H|E) from a prior and the likelihoods P(E|H), P(E|not H).
embed:  turn embedding distances into a likelihood/probability distribution via a softmax.
"""
from __future__ import annotations

from cpu_llm.reasoning._vec import softmax
from cpu_llm.reasoning.base import ReasoningNode, ReasoningResult


class ProbabilisticNode(ReasoningNode):
    name = "probabilistic"
    math = "probability theory, Bayes' rule"
    supports = ("decide", "embed")

    def decide(self, *, prior, likelihood_if_true, likelihood_if_false, **_) -> ReasoningResult:
        """Bayes: posterior = p*L1 / (p*L1 + (1-p)*L0)."""
        p = max(0.0, min(1.0, float(prior)))
        l1, l0 = float(likelihood_if_true), float(likelihood_if_false)
        denom = p * l1 + (1.0 - p) * l0
        posterior = (p * l1 / denom) if denom else p
        return self.result("decide", posterior, "posterior",
                           detail=dict(prior=p, likelihood_if_true=l1, likelihood_if_false=l0))

    def embed(self, *, distances=None, scores=None, temperature: float = 1.0, **_):
        """A probability distribution over candidates. Pass similarity ``scores`` or ``distances`` (negated)."""
        raw = scores if scores is not None else [-float(d) for d in distances]
        return softmax(raw, temperature).tolist()

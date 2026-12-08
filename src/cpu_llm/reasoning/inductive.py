"""Node 8 — inductive reasoning. Math: statistical inductive inference (Laplace/Beta estimate).

decide: generalise from instances. Confidence that the rule holds is the Laplace rule of succession
        (successes + 1) / (trials + 2), a Beta(1,1) posterior mean, with the sample size reported.
embed:  the induced prototype — the centroid of the instance vectors — and the spread around it.
"""
from __future__ import annotations

import numpy as np

from cpu_llm.reasoning._vec import as_matrix
from cpu_llm.reasoning.base import ReasoningNode, ReasoningResult


class InductiveNode(ReasoningNode):
    name = "inductive"
    math = "statistical induction: Laplace rule of succession (Beta posterior)"
    supports = ("decide", "embed")

    def decide(self, *, supporting, total, **_) -> ReasoningResult:
        """Laplace estimate of the generalisation from ``supporting`` of ``total`` observed instances."""
        k, n = int(supporting), int(total)
        estimate = (k + 1) / (n + 2) if n >= 0 else 0.5
        return self.result("decide", estimate, "generalisation confidence",
                           detail=dict(supporting=k, total=n, estimator="laplace_rule_of_succession"))

    def embed(self, *, instances, **_):
        """Prototype (centroid) and mean distance to it (spread) over the instance vectors."""
        matrix = as_matrix(instances)
        centroid = matrix.mean(axis=0)
        spread = float(np.linalg.norm(matrix - centroid, axis=1).mean()) if len(matrix) else 0.0
        return dict(prototype=centroid, spread=spread, n=len(matrix))

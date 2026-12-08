"""Node 3 — analogical reasoning. Math: structure mapping / vector arithmetic (a:b :: c:d).

decide: how well a:b :: c:d holds, as the cosine of the two difference vectors (b-a) and (d-c).
embed:  predict d = c + (b - a); if candidates are given, return them ranked by cosine to the prediction.
"""
from __future__ import annotations

import numpy as np

from cpu_llm.reasoning._vec import as_matrix, cosine
from cpu_llm.reasoning.base import ReasoningNode, ReasoningResult


class AnalogicalNode(ReasoningNode):
    name = "analogical"
    math = "structure mapping / vector arithmetic (a:b::c:d)"
    supports = ("decide", "embed")

    def decide(self, *, a, b, c, d, **_) -> ReasoningResult:
        """Parallel-relation score: cos(b-a, d-c), mapped from [-1,1] to [0,1]."""
        a, b, c, d = (np.asarray(v, dtype=float).ravel() for v in (a, b, c, d))
        score = cosine(b - a, d - c)
        return self.result("decide", (score + 1.0) / 2.0, "relation parallelism", detail=dict(cosine=round(score, 4)))

    def embed(self, *, a, b, c, candidates=None, **_):
        """The completion vector c+(b-a); with candidates, the list of (index, cosine) ranked best first."""
        a, b, c = (np.asarray(v, dtype=float).ravel() for v in (a, b, c))
        prediction = c + (b - a)
        if candidates is None:
            return prediction
        matrix = as_matrix(candidates)
        ranked = sorted(((i, cosine(prediction, row)) for i, row in enumerate(matrix)),
                        key=lambda item: item[1], reverse=True)
        return ranked

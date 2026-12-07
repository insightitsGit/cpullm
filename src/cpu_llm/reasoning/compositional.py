"""Node 6 — compositional reasoning. Math: compositionality — function/λ composition, vector binding.

decide: compose the truth of parts into the truth of the whole under a combinator (conjunction, disjunction,
        negation of a part, or ordered function application), so meaning of the whole follows from the parts.
embed:  bind constituent vectors into one representation by sum, circular convolution (HRR binding) or mean.
"""
from __future__ import annotations

import numpy as np

from cpu_llm.reasoning._vec import as_matrix
from cpu_llm.reasoning.base import ReasoningNode, ReasoningResult


class CompositionalNode(ReasoningNode):
    name = "compositional"
    math = "compositionality: function composition, vector binding (HRR)"
    supports = ("decide", "embed")

    def decide(self, *, parts, operator: str = "and", **_) -> ReasoningResult:
        """``parts`` are truth degrees in [0,1]. operator in {and, or, not, chain} composes them."""
        values = [max(0.0, min(1.0, float(p))) for p in parts]
        if operator == "or":
            value = 1.0 - np.prod([1.0 - v for v in values])
        elif operator == "not":
            value = 1.0 - (values[0] if values else 0.0)
        elif operator == "chain":          # ordered application: the composite is only as strong as the pipeline
            value = float(np.prod(values))
        else:                               # and
            value = float(np.prod(values))
        return self.result("decide", value, f"composed:{operator}", detail=dict(operator=operator, parts=values))

    def embed(self, *, parts, binding: str = "sum", **_):
        """Combine constituent vectors. ``sum``/``mean`` superpose; ``convolution`` binds (circular convolution)."""
        matrix = as_matrix(parts)
        if binding == "mean":
            return matrix.mean(axis=0)
        if binding == "convolution":
            out = matrix[0]
            for row in matrix[1:]:
                out = np.real(np.fft.ifft(np.fft.fft(out) * np.fft.fft(row)))
            return out
        return matrix.sum(axis=0)

"""Node 5 — counterfactual reasoning. Math: potential outcomes / twin-network evaluation of a linear SCM.

decide: in this specific case, would the outcome differ had X been set to a different value? A linear SCM is
        solved once on the factual exogenous values, then again with X clamped (the intervention), keeping the
        same exogenous noise (the twin network). The value is the normalised change in the outcome.
embed:  compare a factual-world embedding with an intervened-world embedding; value is their distance.
"""
from __future__ import annotations

import numpy as np

from cpu_llm.reasoning._vec import cosine
from cpu_llm.reasoning.base import ReasoningNode, ReasoningResult


class CounterfactualNode(ReasoningNode):
    name = "counterfactual"
    math = "potential outcomes / twin-network structural causal model"
    supports = ("decide", "embed")

    def _solve(self, structural, exogenous, clamp):
        """Topologically evaluate v = clamp[v] or exo[v] + sum(w * parent) over a DAG given as {v: [(parent, w)]}."""
        values, visiting = {}, set()

        def value_of(node):
            if node in clamp:
                return clamp[node]
            if node in values:
                return values[node]
            if node in visiting:
                return exogenous.get(node, 0.0)
            visiting.add(node)
            total = exogenous.get(node, 0.0) + sum(w * value_of(p) for p, w in structural.get(node, ()))
            visiting.discard(node)
            values[node] = total
            return total

        return {node: value_of(node) for node in set(structural) | set(exogenous) | set(clamp)}

    def decide(self, *, structural, exogenous, intervention, outcome, factual=None, **_) -> ReasoningResult:
        """``structural`` {node: [(parent, weight)]}; ``intervention`` {node: value}; returns |ΔY| normalised."""
        factual_world = self._solve(structural, exogenous, factual or {})
        counter_world = self._solve(structural, exogenous, {**(factual or {}), **intervention})
        y0, y1 = factual_world.get(outcome, 0.0), counter_world.get(outcome, 0.0)
        change = abs(y1 - y0)
        value = change / (abs(y0) + abs(y1) + 1e-9)
        return self.result("decide", value, "normalised counterfactual change",
                           detail=dict(outcome=outcome, factual=y0, counterfactual=y1, changed=change > 1e-9))

    def embed(self, *, factual_world, intervened_world, **_):
        """Distance between the factual and intervened world embeddings (1 - cosine)."""
        distance = 1.0 - cosine(np.asarray(factual_world), np.asarray(intervened_world))
        return self.result("embed", distance, "world-embedding shift", detail=dict(distance=round(distance, 4)))

"""Node 10 — rough-set reasoning. Math: rough set theory (indiscernibility, lower/upper approximation).

decide: approximate a target set under an indiscernibility partition. The lower approximation is the granules
        wholly inside the target; the upper, the granules that touch it. The value is the accuracy of
        approximation |lower| / |upper| (1.0 = crisp, lower = rougher).
embed:  build the indiscernibility granules by thresholded cosine similarity between item embeddings.
"""
from __future__ import annotations

from cpu_llm.reasoning._vec import unit
from cpu_llm.reasoning.base import ReasoningNode, ReasoningResult


class RoughSetNode(ReasoningNode):
    name = "rough_set"
    math = "rough set theory: indiscernibility, lower/upper approximation"
    supports = ("decide", "embed")

    def decide(self, *, granules, target, **_) -> ReasoningResult:
        """``granules`` is a list of equivalence classes (each a collection of item ids); ``target`` a set of ids."""
        target = set(target)
        lower = [g for g in granules if set(g) <= target]
        upper = [g for g in granules if set(g) & target]
        lower_ids = {i for g in lower for i in g}
        upper_ids = {i for g in upper for i in g}
        accuracy = (len(lower_ids) / len(upper_ids)) if upper_ids else 1.0
        return self.result("decide", accuracy, "approximation accuracy",
                           detail=dict(lower=lower_ids and sorted(lower_ids), upper=upper_ids and sorted(upper_ids),
                                       boundary=sorted(upper_ids - lower_ids)))

    def embed(self, *, items, threshold: float = 0.8, ids=None, **_):
        """Indiscernibility granules: items within ``threshold`` cosine of each other join one class (greedy)."""
        matrix = unit(items)
        ids = list(ids) if ids is not None else list(range(len(matrix)))
        assigned, granules = set(), []
        for i in range(len(matrix)):
            if i in assigned:
                continue
            cls = [ids[i]]
            assigned.add(i)
            for j in range(i + 1, len(matrix)):
                if j not in assigned and float(matrix[i] @ matrix[j]) >= threshold:
                    cls.append(ids[j])
                    assigned.add(j)
            granules.append(cls)
        return granules

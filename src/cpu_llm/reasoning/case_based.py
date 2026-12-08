"""Node 12 — case-based / similarity reasoning. Math: metric spaces, k-nearest-neighbours, prototypes.

decide: decide a query's label by a distance-weighted vote of its k nearest labelled cases; the value is the
        winning label's share of the vote.
embed:  return the k nearest cases to the query with their cosine similarities.
"""
from __future__ import annotations

from collections import defaultdict

from cpu_llm.reasoning._vec import cosine
from cpu_llm.reasoning.base import ReasoningNode, ReasoningResult


class CaseBasedNode(ReasoningNode):
    name = "case_based"
    math = "metric spaces, k-nearest-neighbours, prototypes"
    supports = ("decide", "embed")

    def _nearest(self, query, cases, k):
        scored = sorted(((i, cosine(query, vec)) for i, (vec, _label) in enumerate(cases)),
                        key=lambda item: item[1], reverse=True)
        return scored[:k]

    def decide(self, *, query, cases, k: int = 3, **_) -> ReasoningResult:
        """``cases`` is a list of (vector, label). Distance-weighted k-NN vote."""
        nearest = self._nearest(query, cases, k)
        votes = defaultdict(float)
        for i, sim in nearest:
            votes[cases[i][1]] += max(0.0, sim)
        total = sum(votes.values())
        winner, weight = max(votes.items(), key=lambda item: item[1]) if votes else (None, 0.0)
        return self.result("decide", (weight / total) if total else 0.0, "k-NN vote",
                           detail=dict(label=winner, k=len(nearest),
                                       neighbours=[dict(index=i, similarity=round(s, 4)) for i, s in nearest]))

    def embed(self, *, query, cases, k: int = 3, **_):
        """The k nearest cases as (index, similarity)."""
        return self._nearest(query, cases, k)

"""Node 9 — abductive reasoning. Math: inference to the best explanation (hypothesis posterior).

decide: rank competing hypotheses by prior * explanatory coverage, normalised to a posterior; the value is the
        best hypothesis's share, and the detail carries the full ranking. Frontier's abductive_check is the
        applied, graph-level version of this; this node is the reusable scorer.
embed:  explanatory fit of each hypothesis to the observation as embedding cosine, mapped to [0,1].
"""
from __future__ import annotations

from cpu_llm.reasoning._vec import cosine
from cpu_llm.reasoning.base import ReasoningNode, ReasoningResult


class AbductiveNode(ReasoningNode):
    name = "abductive"
    math = "inference to best explanation: normalised prior x coverage"
    supports = ("decide", "embed")

    def decide(self, *, hypotheses, **_) -> ReasoningResult:
        """``hypotheses`` are dicts with ``name``, ``prior`` and ``coverage`` (fraction of the evidence explained)."""
        scored = [(h["name"], max(0.0, float(h.get("prior", 0.5))) * max(0.0, float(h.get("coverage", 0.0))))
                  for h in hypotheses]
        total = sum(score for _, score in scored)
        ranked = sorted(((name, (score / total) if total else 0.0) for name, score in scored),
                        key=lambda item: item[1], reverse=True)
        best = ranked[0][1] if ranked else 0.0
        return self.result("decide", best, "best-explanation posterior",
                           detail=dict(ranking=[dict(name=n, posterior=round(p, 4)) for n, p in ranked]))

    def embed(self, *, observation, hypotheses, **_):
        """Explanatory fit of each hypothesis vector to the observation vector, as (index, fit) ranked best first."""
        ranked = sorted(((i, (cosine(observation, h) + 1.0) / 2.0) for i, h in enumerate(hypotheses)),
                        key=lambda item: item[1], reverse=True)
        return ranked

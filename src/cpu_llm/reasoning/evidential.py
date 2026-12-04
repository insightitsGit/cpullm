"""Node 11 — evidential reasoning. Math: Dempster-Shafer theory (belief functions, Dempster's rule).

decide: combine independent mass assignments with Dempster's rule of combination, then report belief and
        plausibility for the query hypothesis. The value is the belief; plausibility is in the detail.
embed:  turn embedding similarities into a mass assignment over singleton hypotheses plus an uncertainty mass
        on the whole frame (1 - max similarity), so weak evidence stays uncommitted rather than forced.
"""
from __future__ import annotations

from itertools import product

from cpu_llm.reasoning.base import ReasoningNode, ReasoningResult


def _combine(m1, m2):
    """Dempster's rule over masses keyed by frozenset focal elements. Returns the combined, conflict-normalised mass."""
    combined, conflict = {}, 0.0
    for (a, va), (b, vb) in product(m1.items(), m2.items()):
        inter = a & b
        if inter:
            combined[inter] = combined.get(inter, 0.0) + va * vb
        else:
            conflict += va * vb
    if conflict >= 1.0:
        return {}
    return {focal: value / (1.0 - conflict) for focal, value in combined.items()}


class EvidentialNode(ReasoningNode):
    name = "evidential"
    math = "Dempster-Shafer belief functions, Dempster's rule"
    supports = ("decide", "embed")

    def decide(self, *, masses, query, **_) -> ReasoningResult:
        """``masses`` is a list of {frozenset(hypotheses): mass}; ``query`` a collection of hypotheses."""
        combined = {frozenset(k): float(v) for k, v in masses[0].items()}
        for assignment in masses[1:]:
            combined = _combine(combined, {frozenset(k): float(v) for k, v in assignment.items()})
        q = frozenset(query)
        belief = sum(v for focal, v in combined.items() if focal <= q)
        plausibility = sum(v for focal, v in combined.items() if focal & q)
        return self.result("decide", belief, "belief",
                           detail=dict(belief=round(belief, 4), plausibility=round(plausibility, 4),
                                       conflict_free=bool(combined)))

    def embed(self, *, similarities, labels=None, **_):
        """Mass over singletons from similarities, with leftover mass (1 - max) on the full frame Θ (uncertainty)."""
        sims = [max(0.0, float(s)) for s in similarities]
        labels = list(labels) if labels is not None else list(range(len(sims)))
        total = sum(sims)
        committed = max(sims) if sims else 0.0
        mass = {frozenset([labels[i]]): (committed * sims[i] / total if total else 0.0) for i in range(len(sims))}
        mass[frozenset(labels)] = 1.0 - sum(mass.values())
        return mass

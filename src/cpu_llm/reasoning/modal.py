"""Node 14 — modal reasoning. Math: modal logic, Kripke possible-worlds semantics.

decide: given the truth of a proposition at each world and an accessibility relation from the actual world,
        compute necessity (true in all accessible worlds) and possibility (true in some). The value is the
        necessity degree = fraction of accessible worlds where the proposition holds.
embed:  build the accessibility relation by thresholded similarity between world embeddings.
"""
from __future__ import annotations

from cpu_llm.reasoning._vec import unit
from cpu_llm.reasoning.base import ReasoningNode, ReasoningResult


class ModalNode(ReasoningNode):
    name = "modal"
    math = "modal logic, Kripke possible-worlds semantics"
    supports = ("decide", "embed")

    def decide(self, *, worlds_truth, accessible=None, **_) -> ReasoningResult:
        """``worlds_truth`` maps world -> bool. ``accessible`` is the set of worlds reachable from the actual one."""
        reachable = list(accessible) if accessible is not None else list(worlds_truth)
        truths = [bool(worlds_truth.get(w, False)) for w in reachable]
        necessity = (sum(truths) / len(truths)) if truths else 0.0
        possibility = 1.0 if any(truths) else 0.0
        return self.result("decide", necessity, "necessity degree",
                           detail=dict(necessary=all(truths) if truths else False, possible=bool(any(truths)),
                                       possibility=possibility, worlds=len(reachable)))

    def embed(self, *, worlds, vectors, threshold: float = 0.7, **_):
        """Accessibility relation {world: [accessible worlds]} from similarity >= threshold."""
        matrix = unit(vectors)
        relation = {}
        for i, w in enumerate(worlds):
            relation[w] = [worlds[j] for j in range(len(worlds)) if float(matrix[i] @ matrix[j]) >= threshold]
        return relation

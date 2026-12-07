"""Node 17 — nonmonotonic / default reasoning. Math: default logic, circumscription.

decide: apply a default conclusion (Reiter's "normally, if prerequisite and consistent, conclude") — it holds
        when the prerequisite is present and no defeater (an exception or a contradicting fact) is known. Adding
        a defeater retracts the conclusion, so the inference is nonmonotonic. The value is 1.0 held / 0.0 retracted.
embed:  retract a default when a counterexample embedding sits within a similarity threshold of the conclusion.
"""
from __future__ import annotations

from cpu_llm.reasoning._vec import cosine
from cpu_llm.reasoning.base import ReasoningNode, ReasoningResult


class NonmonotonicNode(ReasoningNode):
    name = "nonmonotonic"
    math = "default logic (Reiter), circumscription"
    supports = ("decide", "embed")

    def decide(self, *, prerequisite, conclusion, facts=(), defeaters=(), **_) -> ReasoningResult:
        """Default holds iff the prerequisite is a known fact and no defeater is known."""
        facts = set(facts)
        fired = prerequisite in facts
        blocked = next((d for d in defeaters if d in facts), None)
        held = fired and blocked is None
        return self.result("decide", 1.0 if held else 0.0, "default conclusion",
                           detail=dict(conclusion=conclusion, fired=fired, defeated_by=blocked, held=held))

    def embed(self, *, conclusion_vector, counterexamples, retract_above: float = 0.85, **_):
        """Retract if any counterexample embedding is within ``retract_above`` cosine of the conclusion."""
        hits = [i for i, vec in enumerate(counterexamples) if cosine(conclusion_vector, vec) >= retract_above]
        held = not hits
        return self.result("embed", 1.0 if held else 0.0, "default (embedding)",
                           detail=dict(held=held, defeating_counterexamples=hits))

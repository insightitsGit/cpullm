"""Node 7 — deductive reasoning. Math: propositional/first-order logic, proof theory.

decide: forward-chaining entailment. Given facts and Horn rules (premises -> conclusion), derive the closure by
        modus ponens and report whether the goal is proved, with the proof path.
embed:  propose candidate next steps by ranking rule heads nearest to the goal in embedding space (advisory).
"""
from __future__ import annotations

from cpu_llm.reasoning._vec import cosine
from cpu_llm.reasoning.base import ReasoningNode, ReasoningResult


class DeductiveNode(ReasoningNode):
    name = "deductive"
    math = "first-order logic, proof theory (modus ponens closure)"
    supports = ("decide", "embed")

    def decide(self, *, facts, rules, goal, **_) -> ReasoningResult:
        """``rules`` are (premises:list, conclusion). Returns 1.0 with a proof if ``goal`` is derivable, else 0.0."""
        known = set(facts)
        proof, changed = [], True
        while changed:
            changed = False
            for premises, conclusion in rules:
                if conclusion not in known and all(p in known for p in premises):
                    known.add(conclusion)
                    proof.append(dict(premises=list(premises), conclusion=conclusion))
                    changed = True
        proved = goal in known
        return self.result("decide", 1.0 if proved else 0.0, "entailment",
                           detail=dict(goal=goal, proved=proved, proof=proof if proved else []))

    def embed(self, *, goal_vector, rule_head_vectors, top_k: int = 3, **_):
        """Rank candidate rule heads by cosine to the goal — which steps to try first. Advisory only."""
        ranked = sorted(((i, cosine(goal_vector, head)) for i, head in enumerate(rule_head_vectors)),
                        key=lambda item: item[1], reverse=True)
        return ranked[:top_k]

"""Node 4 — causal reasoning. Math: structural causal models, do-calculus over a DAG.

decide: does X affect Y? Strength of the strongest directed path in a weighted DAG (product of edge weights
        along a path, maximised over paths). Cycles are ignored by visiting each node once.
embed:  undirected association matrix (cosine) over variable embeddings — a starting point whose direction the
        SCM must still supply; the node says so rather than inventing a direction from embeddings.
"""
from __future__ import annotations

from cpu_llm.reasoning._vec import unit
from cpu_llm.reasoning.base import ReasoningNode, ReasoningResult


class CausalNode(ReasoningNode):
    name = "causal"
    math = "structural causal models, do-calculus (DAGs)"
    supports = ("decide", "embed")

    def decide(self, *, edges, cause, effect, **_) -> ReasoningResult:
        """``edges`` is a list of (source, target, weight in [0,1]). Returns the strongest path strength."""
        graph = {}
        for source, target, weight in edges:
            graph.setdefault(source, []).append((target, max(0.0, min(1.0, float(weight)))))

        best = {cause: 1.0}
        stack = [(cause, 1.0, {cause})]
        reached = 0.0
        while stack:
            node, strength, seen = stack.pop()
            for target, weight in graph.get(node, ()):
                through = strength * weight
                if target == effect:
                    reached = max(reached, through)
                elif target not in seen and through > best.get(target, 0.0):
                    best[target] = through
                    stack.append((target, through, seen | {target}))
        return self.result("decide", reached, "max directed-path strength",
                           detail=dict(cause=cause, effect=effect, reachable=reached > 0.0))

    def embed(self, *, variables, names=None, **_):
        """Undirected association (cosine) matrix. Direction is left to the SCM, by design."""
        matrix = unit(variables)
        assoc = (matrix @ matrix.T).tolist()
        return dict(association=assoc, names=list(names) if names else None,
                    note="undirected; causal direction requires the structural model")

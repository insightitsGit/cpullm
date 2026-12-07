"""Node 13 — dialectical / argumentation reasoning. Math: Dung abstract argumentation frameworks.

decide: compute the grounded extension of a framework (arguments + attack relation) by the characteristic
        function's least fixed point — the arguments defended against every attacker. The value is the fraction
        of arguments that are accepted; whether a queried argument is in the extension is in the detail.
embed:  infer an attack edge between two arguments when their embeddings are strongly opposed (cosine below a
        negative threshold); supportive/neutral pairs produce no attack. Advisory.
"""
from __future__ import annotations

from cpu_llm.reasoning._vec import cosine
from cpu_llm.reasoning.base import ReasoningNode, ReasoningResult


class ArgumentationNode(ReasoningNode):
    name = "argumentation"
    math = "Dung abstract argumentation frameworks (grounded extension)"
    supports = ("decide", "embed")

    def decide(self, *, arguments, attacks, query=None, **_) -> ReasoningResult:
        """``attacks`` is a list of (attacker, target). Returns the grounded extension and its size fraction."""
        args = list(arguments)
        attackers = {a: set() for a in args}
        for src, dst in attacks:
            attackers.setdefault(dst, set()).add(src)
            attackers.setdefault(src, set())

        accepted, rejected = set(), set()
        changed = True
        while changed:
            changed = False
            for a in args:
                if a in accepted or a in rejected:
                    continue
                incoming = attackers.get(a, set())
                if incoming <= rejected:                       # every attacker is already defeated -> accept
                    accepted.add(a); changed = True
                elif incoming & accepted:                      # attacked by an accepted argument -> reject
                    rejected.add(a); changed = True
        value = len(accepted) / len(args) if args else 0.0
        return self.result("decide", value, "grounded extension",
                           detail=dict(accepted=sorted(map(str, accepted)), rejected=sorted(map(str, rejected)),
                                       query=query, query_accepted=(query in accepted) if query is not None else None))

    def embed(self, *, arguments, vectors, oppose_below: float = -0.2, **_):
        """Attack edges where two argument embeddings are opposed (cosine < oppose_below)."""
        edges = []
        for i in range(len(arguments)):
            for j in range(i + 1, len(arguments)):
                if cosine(vectors[i], vectors[j]) < oppose_below:
                    edges.append((arguments[i], arguments[j]))
        return edges

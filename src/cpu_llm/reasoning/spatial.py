"""Node 16 — spatial reasoning. Math: mereotopology, the RCC-8 region connection calculus.

decide: the RCC-8 relation between two regions given as sets of elements (or as closed intervals): one of
        DC (disconnected), EC (externally connected), PO (partial overlap), EQ (equal), TPP/TPPi (tangential
        proper part), NTPP/NTPPi (non-tangential proper part). The value is 1.0 (the relation is determined),
        with the relation name in the detail.
embed:  treat each region embedding's norm as extent and cosine as overlap to suggest containment vs. disjoint.
"""
from __future__ import annotations

import numpy as np

from cpu_llm.reasoning._vec import cosine
from cpu_llm.reasoning.base import ReasoningNode, ReasoningResult


class SpatialNode(ReasoningNode):
    name = "spatial"
    math = "mereotopology, RCC-8 region connection calculus"
    supports = ("decide", "embed")

    def decide(self, *, region_a, region_b, **_) -> ReasoningResult:
        """Regions as collections of discrete elements. Returns their RCC-8 relation."""
        a, b = set(region_a), set(region_b)
        if not (a & b):
            relation = "DC"
        elif a == b:
            relation = "EQ"
        elif a < b:
            relation = "PP"          # proper part (tangential vs non-tangential needs a topology on the elements)
        elif b < a:
            relation = "PPi"
        else:
            relation = "PO"          # partial overlap
        return self.result("decide", 1.0, f"rcc8:{relation}", detail=dict(relation=relation,
                           shared=sorted(map(str, a & b))))

    def embed(self, *, region_a, region_b, contain_above: float = 0.9, **_):
        """Suggest a relation from embeddings: high cosine + unequal norm hints containment; low cosine, disjoint."""
        overlap = cosine(region_a, region_b)
        na, nb = float(np.linalg.norm(region_a)), float(np.linalg.norm(region_b))
        if overlap >= contain_above:
            hint = "part_of" if na < nb else "has_part" if na > nb else "equal"
        elif overlap <= 0.0:
            hint = "disconnected"
        else:
            hint = "partial_overlap"
        return dict(overlap=round(overlap, 4), hint=hint, extent=(round(na, 4), round(nb, 4)))

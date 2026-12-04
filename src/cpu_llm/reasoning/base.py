"""Shared contract for the conceptual-reasoning nodes.

Each node is one mode of conceptual reasoning that has a stable mathematical equivalent (fuzzy set theory,
probability, structural causal models, and so on). Every node is:

* **advisory** — it never changes a deterministic result, writes nothing to the index, and labels its output
  ``UNVERIFIED_HYPOTHESIS`` with ``promotion='blocked'`` and the provenance it used;
* **two-way** — it exposes ``decide(...)`` (take claims/evidence, return a graded verdict) and ``embed(...)``
  (produce the node's own representation first, to reason in that space). A node may support one mode fully and
  the other as a thin helper; ``supports`` says which.

Nodes are registered by name (:mod:`cpu_llm.reasoning.registry`) so the pipeline and the recovery passes can
call any of them on demand. The classes hold no snapshot state: the caller passes the authorized rows, the
encoder and the claim payload, exactly as :func:`cpu_llm.fuzzy_recovery.fuzzy_conceptual_recovery` does.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

CLAIM_STATUS = "UNVERIFIED_HYPOTHESIS"


@dataclass
class ReasoningResult:
    """One node's advisory output. ``value`` is the node's graded verdict in [0, 1] (membership, probability,
    belief, acceptance degree, ...); ``label`` is its short reading; ``detail`` holds the node-specific receipt."""
    node: str
    mode: str                       # "decide" or "embed"
    math: str
    value: float
    label: str
    detail: dict = field(default_factory=dict)
    evidence: list = field(default_factory=list)
    claim_status: str = CLAIM_STATUS
    promotion: str = "blocked"
    index_write: bool = False

    def public(self) -> dict:
        return dict(schema=f"reasoning.{self.node}.v1", node=self.node, mode=self.mode, math=self.math,
                    claim_status=self.claim_status, promotion=self.promotion, index_write=self.index_write,
                    value=round(float(self.value), 4), label=self.label, detail=self.detail,
                    evidence=self.evidence)


class ReasoningNode:
    """Base class. Subclasses set ``name``, ``math`` and ``supports`` and implement the modes they offer.

    The default ``decide``/``embed`` raise ``NotImplementedError`` so a half-implemented node is explicit rather
    than silently empty. ``supports`` is a tuple of the modes the node actually implements.
    """

    name: str = ""
    math: str = ""
    supports: tuple[str, ...] = ("decide", "embed")

    def decide(self, **payload: Any) -> ReasoningResult:
        raise NotImplementedError(f"{self.name}: decide mode not implemented")

    def embed(self, **payload: Any) -> Any:
        raise NotImplementedError(f"{self.name}: embed mode not implemented")

    def result(self, mode: str, value: float, label: str, **rest: Any) -> ReasoningResult:
        """Build a result already stamped with this node's name, math and the advisory guarantees."""
        return ReasoningResult(node=self.name, mode=mode, math=self.math, value=float(value), label=label,
                               detail=rest.get("detail", {}), evidence=rest.get("evidence", []))

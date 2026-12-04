"""Conceptual-reasoning nodes, each a mode of reasoning with a stable mathematical equivalent.

Every node is advisory (no index writes, output labelled UNVERIFIED_HYPOTHESIS with provenance) and two-way
(``decide`` returns a graded verdict; ``embed`` produces the node's own representation first). Call one by name:

    from cpu_llm.reasoning import get, available
    node = get("fuzzy")
    node.decide(degrees=[0.8, 0.6]).public()
"""
from cpu_llm.reasoning.base import CLAIM_STATUS, ReasoningNode, ReasoningResult
from cpu_llm.reasoning.registry import available, describe, get

__all__ = ["get", "available", "describe", "ReasoningNode", "ReasoningResult", "CLAIM_STATUS"]

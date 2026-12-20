"""Name registry for the conceptual-reasoning nodes, so any can be called on demand.

The pipeline and the recovery passes look a node up by name rather than importing it, which keeps the set open:
a new node registers itself by being listed here. ``get`` returns a fresh instance; nodes hold no snapshot
state, so instances are cheap and safe to make per call.
"""
from __future__ import annotations

from cpu_llm.reasoning.base import ReasoningNode

# name -> "module:ClassName", imported lazily so one broken or heavy node never blocks the rest.
_NODES: dict[str, str] = {
    "fuzzy": "cpu_llm.reasoning.fuzzy:FuzzyNode",
    "probabilistic": "cpu_llm.reasoning.probabilistic:ProbabilisticNode",
    "analogical": "cpu_llm.reasoning.analogical:AnalogicalNode",
    "causal": "cpu_llm.reasoning.causal:CausalNode",
    "counterfactual": "cpu_llm.reasoning.counterfactual:CounterfactualNode",
    "compositional": "cpu_llm.reasoning.compositional:CompositionalNode",
    "deductive": "cpu_llm.reasoning.deductive:DeductiveNode",
    "inductive": "cpu_llm.reasoning.inductive:InductiveNode",
    "abductive": "cpu_llm.reasoning.abductive:AbductiveNode",
    "rough_set": "cpu_llm.reasoning.rough_set:RoughSetNode",
    "evidential": "cpu_llm.reasoning.evidential:EvidentialNode",
    "case_based": "cpu_llm.reasoning.case_based:CaseBasedNode",
    "argumentation": "cpu_llm.reasoning.argumentation:ArgumentationNode",
    "modal": "cpu_llm.reasoning.modal:ModalNode",
    "temporal": "cpu_llm.reasoning.temporal:TemporalNode",
    "spatial": "cpu_llm.reasoning.spatial:SpatialNode",
    "nonmonotonic": "cpu_llm.reasoning.nonmonotonic:NonmonotonicNode",
    "possibilistic": "cpu_llm.reasoning.possibilistic:PossibilisticNode",
}


def available() -> list[str]:
    """Every registered node name, in a stable order."""
    return list(_NODES)


def _load(path: str):
    module_name, class_name = path.split(":")
    import importlib
    return getattr(importlib.import_module(module_name), class_name)


def get(name: str) -> ReasoningNode:
    """A fresh instance of the node, or KeyError naming the known nodes."""
    try:
        path = _NODES[name]
    except KeyError:
        raise KeyError(f"unknown reasoning node {name!r}; known: {', '.join(_NODES)}") from None
    from cpu_llm.sun_deep_trace import wrap_node
    return wrap_node(_load(path)())


def describe() -> list[dict]:
    """Name, math equivalent and the modes each node supports — for listing the roster without running anything."""
    out = []
    for name in _NODES:
        try:
            node = get(name)
            out.append(dict(name=name, math=node.math, supports=list(node.supports), status="ready"))
        except Exception as error:  # a node not yet built is reported, not fatal
            out.append(dict(name=name, math="", supports=[], status=f"unavailable: {type(error).__name__}"))
    return out


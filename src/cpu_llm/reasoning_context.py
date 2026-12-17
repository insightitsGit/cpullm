"""Opt-in node-facing reasoning context.

Construct only from evidence already authorized by the application.
This is a defense-in-depth boundary, not a replacement for authentication.
"""
from copy import deepcopy
from cpu_llm.reasoning_tools import invoke, list_tools
from cpu_llm.access import source_allowed

class ReasoningContext:
    def __init__(self, *, rows=(), facts=(), scope=None, snapshot=None, allowed_tools=None, max_calls=16, relation_context=None):
        if type(max_calls) is not int or not 1 <= max_calls <= 64:
            raise ValueError("Invalid reasoning call budget")
        self._snapshot = deepcopy(snapshot)
        self._scope = None if scope is None else tuple(scope)
        self._rows = tuple(deepcopy(r) for r in rows if source_allowed(r["document_id"], self._scope))
        # Structured facts require provenance even when scope is unrestricted.
        self._facts = tuple(deepcopy(f) for f in facts if source_allowed(f["document_id"], self._scope))
        if len(self._rows)+len(self._facts)>10000:
            raise ValueError("Evidence row budget exceeded")
        self._allowed = frozenset(list_tools() if allowed_tools is None else allowed_tools)
        if not self._allowed.issubset(list_tools()):
            raise ValueError("Unknown reasoning tool")
        self._remaining = max_calls
        packet = deepcopy(relation_context or {})
        by_id = {r["document_id"]: str(r.get("chunk_text", "")) for r in self._rows}
        packet["source_statements"] = [c for c in packet.get("source_statements", [])
            if c.get("document_id") in by_id and c.get("quote") and c["quote"] in by_id[c["document_id"]]
            and c.get("status") == "source_stated"][:24]
        from cpu_llm.qualified_relations import valid_record
        packet["qualified_statements"] = [c for c in packet.get("qualified_statements",[])
            if c.get("document_id") in by_id and valid_record(c,c["document_id"],by_id[c["document_id"]],packet.get("foundation_release"))][:24]
        self._relation_context = packet

    @property
    def relation_context(self):
        return deepcopy(self._relation_context)

    def advise(self, subject, predicate, object_):
        if self._remaining <= 0:
            raise RuntimeError("Reasoning call budget exhausted")
        from cpu_llm.foundation_reasoning import evaluate_claim
        self._remaining -= 1
        return evaluate_claim(subject,predicate,object_,self._relation_context)

    def available(self):
        return tuple(sorted(self._allowed))

    @property
    def remaining(self):
        return self._remaining

    def call(self, name, **arguments):
        if name not in self._allowed:
            raise PermissionError("Reasoning tool not allowed")
        if self._remaining <= 0:
            raise RuntimeError("Reasoning call budget exhausted")
        if {"rows","facts","scope","snapshot"}.intersection(arguments):
            raise ValueError("Evidence overrides are prohibited")
        self._remaining -= 1
        if name == "logical":
            arguments["rows"] = deepcopy(list(self._rows))
            arguments["scope"] = self._scope
            arguments["snapshot"] = deepcopy(self._snapshot)
        elif name != "constraints":
            arguments["facts"] = deepcopy(list(self._facts))
        return invoke(name, **arguments)


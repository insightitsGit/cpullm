"""Bounded modal action handoff. Ambiguous operators remain non-executable."""
import os
import re

_AMBIGUOUS = {
    "can": ("ability", "permission", "possibility"),
    "could": ("ability", "permission", "possibility"),
    "may": ("permission", "possibility"),
    "might": ("possibility",),
    "should": ("recommendation", "expectation", "obligation"),
    "would": ("conditional", "intention"),
    "shall": ("future", "obligation"),
}


def enabled():
    return (os.getenv("CPU_LLM_SUN_MODAL_BINDING") == "1"
            and os.getenv("CPU_LLM_SUN_RELATION_COMPILER") == "1"
            and os.getenv("CPU_LLM_LOGICAL_COMPILER") == "1"
            and os.getenv("CPU_LLM_COMPOSITIONAL_COMPILER") == "1")


def ambiguous_question(text):
    m = re.match(r"^(can|could|may|might|should|would|shall)\s+", text, re.I)
    return m[1].casefold() if m else None


def candidate_handoff(question, candidate):
    """Use fully covered original action only for scoped sense retrieval."""
    if not enabled() or not candidate or len(candidate) != 5:
        return None
    prefix = ambiguous_question(question)
    if prefix is None or candidate[4] != "unresolved:" + prefix:
        return None
    match = re.fullmatch(r"([A-Za-z]+)\s+([^?!;\n]{1,400})\?", question)
    if not match or match[1].casefold() != prefix:
        return None
    senses = list(_AMBIGUOUS[prefix])
    query = " ".join([match[2], *senses])
    return dict(schema="sun-modal-candidate-v1", operator=prefix,
                action_atom=list(candidate), sense_candidates=senses,
                status="requires_modal_sense_evidence", reasoning_admission=False,
                index_write=False, search_target=dict(kind="modal_sense_evidence",
                    query=query, reasoning_admission=False))

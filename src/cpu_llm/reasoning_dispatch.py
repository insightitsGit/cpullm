"""Dispatch structured proposals without granting them evidence authority."""
from cpu_llm.research_predicate_bridge import candidates

def propose_relationships(rows):
    return [candidate for row in rows
            for candidate in candidates(row["document_id"],row["chunk_text"])]

def dispatch(context, proposal):
    if not isinstance(proposal,dict) or set(proposal)!={"tool","arguments"}:
        raise ValueError("Expected tool and arguments")
    if not isinstance(proposal["tool"],str) or not isinstance(proposal["arguments"],dict):
        raise ValueError("Invalid reasoning proposal")
    return context.call(proposal["tool"],**proposal["arguments"])

"""Candidate service with explicit verification partition; no memory writes."""
from cpu_llm.access import source_allowed
from cpu_llm.hybrid_predicates import extract_predicates
from cpu_llm.predicate_verify import verify_candidate

def analyze_predicates(rows, *, scope=None, clause_verification=False, **options):
    scoped=[r for r in rows if source_allowed(r["document_id"],scope)]
    result=extract_predicates(scoped,scope=scope,**options)
    supported=[]
    unresolved=[]
    for candidate in result["candidates"]:
        from cpu_llm.predicate_clause_verify import verify_clause
        direct=verify_candidate(candidate,scoped)
        embedded=clause_verification and not direct and verify_clause(candidate,scoped)
        if direct or embedded:
            supported.append(dict(candidate,verification="explicit_surface_grammar_v1" if direct else "embedded_passive_grammar_v1",
                                  status="source_supported_candidate",world_truth_verified=False))
        else:
            unresolved.append(candidate)
    return dict(result,source_supported=supported,unresolved=unresolved,
                reasoning_admission=False)

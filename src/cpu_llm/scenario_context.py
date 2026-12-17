"""Preserve a single decision question and its unverified scenario.

This evidence route does not evaluate reviewed policy or invent antecedents.
It retrieves with the question AND with the scenario; only indexed sources
are evidence. Multiple requests and stateful turns retain the usual planner.
"""
import re
from hashlib import sha256
from cpu_llm.access import keep_allowed

_POLAR = re.compile(r"^(?:can|could|do|does|did|is|are|am|was|were|will|would|should|must|may|have|has)\b",re.I)
_SCENARIO = re.compile(r"^(?:I|my|we|our|he|she|they|the|a|an|this|that)\b",re.I)
_REQUEST = re.compile(r"(?:^|[.!;]\s+|\n\s*)(?:please\s+|(?:also|then)\s+)?(?:tell me|explain|summari[sz]e|describe|list|compare|calculate|ignore|answer|write|provide|show|give|find|search|translate|do not|don't)\b",re.I)


def parse_scenario(message):
    if not isinstance(message,str) or len(message)>8000 or message.count("?")!=1 or "```" in message:
        return None
    explicit=re.fullmatch(r"\s*Context:\s*(?P<context>.+?)\s*Questions?:\s*(?P<question>.+?\?)\s*",message,re.I|re.S)
    if explicit:
        scenario=explicit["context"].strip()
        question=explicit["question"].strip()
    else:
        first,_,scenario=message.partition("?")
        question=first.strip()+"?"
        scenario=scenario.strip()
        if not _SCENARIO.match(scenario):
            return None
    # A decision question can include a declarative introduction, retained
    # as part of the verbatim question, not dropped into a separate task.
    question_tail=re.split(r"[.!]\s+",question)[-1].strip()
    if not _POLAR.match(question_tail) or _REQUEST.search(scenario) or _REQUEST.search(question):
        return None
    if len(scenario.split())<5 or len(question)>1000:
        return None
    return dict(question=question,scenario=scenario,scenario_status="user_supplied_unverified",reference_status="preserved_not_resolved")


def execute_scenario(app, original, plan, context, options):
    from cpu_llm.pipeline import _with_graph_paragraphs
    from cpu_llm.semantic_foundation import relation_context
    allowed=None if context is None else context.allowed_sources
    as_of=options.get("as_of")
    question=plan["question"]
    # Preserve references and context rather than guessing global entity names.
    full=question+" "+plan["scenario"]
    passages={}
    scores={}
    for query in (question,full):
        if allowed is None:
            rows=app.index.search(query,top_k=10,as_of=as_of)
        else:
            rows=app.index.search_allowed(query,set(allowed),top_k=10,as_of=as_of)
        for rank,row in enumerate(keep_allowed(rows,allowed),1):
            doc=row["document_id"]
            passages.setdefault(doc,row)
            scores[doc]=scores.get(doc,0)+1/(60+rank)
    intent=app.index.intent_for(full)
    base=[passages[doc] for doc in sorted(scores,key=lambda d:(-scores[d],d))[:10]]
    hits=_with_graph_paragraphs(app,full,base,allowed=allowed,as_of=as_of,intent=intent)
    hits=keep_allowed(hits,allowed)
    packet=relation_context(hits,intent.get("foundation"),allowed)
    # No source passage is promoted to an answer merely because retrieval
    # succeeded. The reviewed policy evaluator remains a separate path.
    status="partial" if hits else "insufficient_evidence"
    evidence=[]
    for row in hits[:10]:
        quote=str(row.get("chunk_text") or "")
        if quote:
            evidence.append(dict(document_id=row["document_id"],quote=quote[:500],
                start=0,end=min(len(quote),500),source_sha256=sha256(quote.encode()).hexdigest(),
                status="retrieved_candidate_not_proof"))
    result=dict(message=original,original_message=original,tenant_id=app.tenant_id,
        status=status,answer_status=status,answer=None,needs_clarification=False,audit_passed=False,
        scenario_context=plan,scenario_retrieval=dict(base_ids=[r["document_id"] for r in base],strategy="reciprocal_rank_fusion_top10"),passages=hits,related=[],answer_evidence=[],supporting_evidence=evidence,
        relation_context=packet,reply=dict(answer_status=status,text=(
            "I retrieved potentially relevant source passages, but cannot establish a decision from the supplied scenario and verified rules."
            if hits else "I could not retrieve relevant source evidence to establish a decision.")))
    if context is not None:
        result.update(caller_id=context.caller_id,request_id=context.request_id)
    return result

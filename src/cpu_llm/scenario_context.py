"""Preserve a single decision question and its unverified scenario.

This evidence route does not evaluate reviewed policy or invent antecedents.
It retrieves with the question AND with the scenario; only indexed sources
are evidence. Multiple requests and stateful turns retain the usual planner.
"""
import re
import os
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
            if os.getenv("CPU_LLM_SEMANTIC_QUERY_GRAPH")!="1" or scenario:
                return None
            from cpu_llm.semantic_query_graph import prompt_graph
            pieces=re.split(r"(?<=[.!])\s+",question)
            if len(pieces)<2:
                return None
            scenario,question=" ".join(pieces[:-1]),pieces[-1]
            if prompt_graph(question,scenario)["status"]!="ground_ready":
                return None
    # A decision question can include a declarative introduction, retained
    # as part of the verbatim question, not dropped into a separate task.
    question_tail=re.split(r"[.!]\s+",question)[-1].strip()
    if not _POLAR.match(question_tail) or _REQUEST.search(scenario) or _REQUEST.search(question):
        return None
    if len(scenario.split())<5 or len(question)>1000:
        return None
    return dict(question=question,scenario=scenario,scenario_status="user_supplied_unverified",reference_status="preserved_not_resolved")


def _condition_text(atom):
    subject,predicate,obj,negative,modality=atom
    subject={"@request:individual":"you","@request:group":"your group"}.get(subject,subject)
    if predicate=="is_a":
        return f"{subject} {'is not' if negative else 'is'} classified as {obj}"
    if predicate=="has_state":
        return f"{subject} {'is not' if negative else 'is'} {obj}"
    if predicate.startswith("event:"):
        _,verb,tense=predicate.split(":",2)
        return f"{subject}: {'not ' if negative else ''}{verb} {'' if obj=='@intransitive' else obj} ({tense})".strip()
    return f"{subject} {'not ' if negative else ''}{predicate.replace('_',' ')} {obj}"

def execute_scenario(app, original, plan, context, options):
    from cpu_llm.pipeline import _with_graph_paragraphs
    from cpu_llm.semantic_foundation import relation_context
    allowed=None if context is None else context.allowed_sources
    as_of=options.get("as_of")
    question=plan["question"]
    # Preserve references and context rather than guessing global entity names.
    full=question+" "+plan["scenario"]
    enhanced=os.getenv("CPU_LLM_SEMANTIC_QUERY_GRAPH")=="1"
    graph=getattr(app,"knowledge_graph",None)
    semantic=None
    stored=[]
    queries=[question,full]
    if enhanced:
        from cpu_llm.semantic_query_graph import prompt_graph
        semantic=prompt_graph(question,plan["scenario"],graph.semantic_parser() if graph is not None and hasattr(graph,"semantic_parser") else None)
        if semantic["status"]=="ground_ready":
            canonical=semantic["normalized_question"]+" "+" ".join(a["normalized"]+"." for a in semantic["assumptions"])
            if canonical not in queries and (semantic["normalized_question"]!=question or any(a["normalized"]!=a["text"] for a in semantic["assumptions"])):
                queries.append(canonical)
    passages={}
    scores={}
    full_tensor=None
    for query in queries:
        tensor=app.index.encode_query(query) if enhanced else None
        if query==full:
            full_tensor=tensor
        if allowed is None:
            rows=app.index.search(query,top_k=10,as_of=as_of,**({"query_tensor":tensor} if enhanced else {}))
        else:
            rows=app.index.search_allowed(query,set(allowed),top_k=10,as_of=as_of,**({"query_tensor":tensor} if enhanced else {}))
        for rank,row in enumerate(keep_allowed(rows,allowed),1):
            doc=row["document_id"]
            passages.setdefault(doc,row)
            scores[doc]=scores.get(doc,0)+1/(60+rank)
    intent=app.index.intent_for(full,**({"query_tensor":full_tensor} if enhanced else {}))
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
    if semantic is not None:
        from cpu_llm.semantic_query_graph import align_candidates
        stored=graph.semantic_for_documents(hits,allowed=allowed) if graph is not None and hasattr(graph,"semantic_for_documents") and as_of is None else []
        semantic["stored_source_graphs"]=len(stored)
        semantic["stored_source_frames"]=sum(len(g["frames"]) for g in stored)
        semantic["advisory_alignments"]=align_candidates(semantic,stored,graph) if stored else []
        semantic["retrieval_variants"]=len(queries)
        result["semantic_query_graph"]=semantic
    # SUN alone gets the advisory root projection of the already-read graph.
    # No extra index, model, proof call or modification of legacy retrieval.
    if enhanced and os.getenv("CPU_LLM_SEMANTIC_NODE")=="1" and getattr(app,"foundation",None) is not None:
        try:
            from cpu_llm.semantic_root_profile import build_root_profile
            result["semantic_root_profile"]=build_root_profile(semantic,question,plan["scenario"],stored,hits,
                app.foundation,allowed=allowed)
        except Exception as error:
            result["semantic_root_profile"]=dict(status="unavailable",error_kind=type(error).__name__,
                reasoning_admission=False,index_write=False)
    if os.getenv("CPU_LLM_CONDITION_BINDING")=="1" and packet.get("foundation_release"):
        from cpu_llm.reasoning_context import ReasoningContext
        from cpu_llm.qualified_relations import valid_record
        # Hydrate already-selected chunks, not new passages. This exposes
        # stored intermediate premises that initial endpoint ranking missed.
        graph=getattr(app,"knowledge_graph",None)
        compiled=[]
        if as_of is None and graph is not None and hasattr(graph,"qualified_for_documents"):
            compiled=graph.qualified_for_documents([r["document_id"] for r in hits],allowed=allowed)
        texts={r["document_id"]:str(r.get("chunk_text","")) for r in hits}
        seen=set()
        records=[]
        for r in [*packet.get("qualified_statements",[]),*compiled]:
            key=(r.get("document_id"),r.get("start"),r.get("end"))
            if key not in seen and r.get("binding") and r.get("document_id") in texts and valid_record(
                    r,r["document_id"],texts[r["document_id"]],packet["foundation_release"]):
                records.append(r)
                seen.add(key)
        binding_packet=dict(packet,qualified_statements=records[:64])
        reasoning=ReasoningContext(rows=hits,scope=allowed,snapshot=as_of,relation_context=binding_packet,max_calls=1,max_qualified=64)
        binding=reasoning.bind_conditions(question,plan["scenario"])
        if os.getenv("CPU_LLM_LOGICAL_COMPILER")=="1" and enhanced:
            from cpu_llm.logical_binding import bind_compiled
            # Keep all old verified/contradictory decisions intact. The new
            # compiler handles uncovered language; also try unresolved goals
            # when a new event/permission/variable structure exists in source.
            new_structure=any(r["rule"]["variable"] or any(a[1].startswith("event:") for a in [r["rule"]["head"],*r["rule"]["premises"]])
                for g in stored for r in (g.get("logical_compilation") or {}).get("rules",[]))
            if binding["status"] in {"unsupported_grammar","unsupported_modality"} or (binding["status"]=="unresolved" and new_structure):
                compiled_binding=bind_compiled(hits,stored,question,plan["scenario"],release=packet["foundation_release"],
                    scope=allowed,nlp=graph.semantic_parser() if graph is not None and hasattr(graph,"semantic_parser") else None)
                result["logical_compilation"]=compiled_binding
                if compiled_binding["proof_verified"] or compiled_binding["status"] in {"conflicting","conflicting_assumptions","conflicting_source_versions"}:
                    binding=compiled_binding
        result["condition_binding"]=binding
        if binding["proof_verified"]:
            status="derived_inference"
            answer={"yes":"Yes","no":"No","conditional":"Conditional"}[binding["decision"]]
            if binding["decision"]=="conditional":
                text="Conditional: the retrieved source rules establish the indicated outcome only under the following sufficient, unverified conditions."
                for branch in binding["branches"]:
                    conditions=[_condition_text(a) for a in branch["sufficient_conditions"]]
                    text+="\n"+branch["decision"].capitalize()+" if "+"; ".join(conditions)+"."
            else:
                text=f"{answer}, under the supplied scenario and the retrieved source rules."
            text+="".join(f"\n[{e['document_id']}] {e['quote']}" for e in binding["evidence"])
            result.update(status=status,answer_status=status,answer=answer,
                answer_evidence=binding["evidence"],judgment=dict(outcome="verified_under_assumptions",verification="replayed_ground_rule_proof"),
                reply=dict(text=text,body=text,answer_status=status,answer_evidence=binding["evidence"]))
        elif binding["status"] in {"conflicting","conflicting_assumptions","conflicting_source_versions"}:
            result.update(status="conflicting",answer_status="conflicting",
                reply=dict(answer_status="conflicting",text="The supplied assumptions or retrieved rules conflict; no decision is established."))
    # Optional knowledge-directed second pass. Keep the first provider result
    # and every original answer/proof field intact; extra evidence is shadow only.
    if (os.getenv("CPU_LLM_SEMANTIC_NODE")=="1" and os.getenv("CPU_LLM_SEMANTIC_HOPS")=="1"
            and as_of is None and enhanced and result["answer_status"] in {"partial","insufficient_evidence"}
            and result.get("semantic_root_profile",{}).get("status")=="advisory_only"):
        try:
            from cpu_llm.semantic_hops import run_semantic_hops
            hop_rows,hop_receipt=run_semantic_hops(app,question,plan["scenario"],hits,
                result["semantic_root_profile"],result.get("logical_compilation") or result.get("condition_binding") or {},
                allowed=allowed,expand=_with_graph_paragraphs)
            result["semantic_hops"]=hop_receipt
            result["passages"]=hop_rows
        except Exception as error:
            result["semantic_hops"]=dict(status="unavailable",error_kind=type(error).__name__,
                promotion="blocked",index_write=False,verified_candidate=False)
    if result["answer_status"]=="partial":
        result.update(incomplete=True,stop_reason="condition_binding_unresolved")
    if context is not None:
        result.update(caller_id=context.caller_id,request_id=context.request_id)
    return result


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


def parse_standalone(message):
    """Reuse scenario parsing, additionally accept one complete polar query."""
    plan=parse_scenario(message)
    if plan is not None:
        return dict(plan,execution_mode="standalone")
    if not isinstance(message,str):return None
    q=message.strip()
    if (len(q)>1000 or not _POLAR.match(q) or not re.fullmatch(r"[^.!?;:\n]+\?",q)
            or _REQUEST.search(q) or "```" in q):
        return None
    return dict(question=q,scenario="",scenario_status="absent",
                reference_status="preserved_not_resolved",execution_mode="standalone")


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

from cpu_llm.sun_deep_trace import traced_scenario,lookup,event as trace_event

@traced_scenario
def execute_scenario(app, original, plan, context, options, *, overlay_rows=None):
    from cpu_llm.pipeline import _with_graph_paragraphs
    from cpu_llm.semantic_foundation import relation_context
    allowed=None if context is None else context.allowed_sources
    as_of=options.get("as_of")
    question=plan["question"]
    sun = overlay_rows is not None or os.getenv("CPU_LLM_SEMANTIC_NODE")=="1"
    diagnostics=None
    if sun and os.getenv("CPU_LLM_SUN_TRACE")=="1":
        from cpu_llm.semantic_diagnostics import SemanticDiagnostics,row_refs
        diagnostics=SemanticDiagnostics()
        diagnostics.emit("scenario_admission",status="accepted",source_scope="restricted" if allowed is not None else "unrestricted")
    # Preserve references and context rather than guessing global entity names.
    full=question+" "+plan["scenario"] if plan["scenario"] or plan.get("execution_mode")!="standalone" else question
    enhanced=os.getenv("CPU_LLM_SEMANTIC_QUERY_GRAPH")=="1"
    graph=getattr(app,"knowledge_graph",None)
    semantic=None
    stored=[]
    queries=[question] if full==question else [question,full]
    if enhanced:
        from cpu_llm.semantic_query_graph import prompt_graph
        semantic=prompt_graph(question,plan["scenario"],graph.semantic_parser() if graph is not None and hasattr(graph,"semantic_parser") else None)
        if semantic["status"]=="ground_ready":
            canonical=semantic["normalized_question"]+" "+" ".join(a["normalized"]+"." for a in semantic["assumptions"])
            if canonical not in queries and (semantic["normalized_question"]!=question or any(a["normalized"]!=a["text"] for a in semantic["assumptions"])):
                queries.append(canonical)
    if diagnostics:
        diagnostics.emit("query_graph",status=(semantic or {}).get("status","disabled"),variants=len(queries),frames=len((semantic or {}).get("frames",[])))
    passages={}
    scores={}
    full_tensor=None
    if overlay_rows is not None:
        # Trusted, already checked original evidence. Do not rerun base search.
        base=list(overlay_rows)
        intent=app.index.intent_for(full)
        lookup("original_engine_handoff",full,base)
    else:
        for query in queries:
            tensor=app.index.encode_query(query) if enhanced else None
            if enhanced:trace_event("encode_query",variant=queries.index(query),status="returned")
            if query==full:
                full_tensor=tensor
            if allowed is None:
                rows=app.index.search(query,top_k=10,as_of=as_of,**({"query_tensor":tensor} if enhanced else {}))
            else:
                rows=app.index.search_allowed(query,set(allowed),top_k=10,as_of=as_of,**({"query_tensor":tensor} if enhanced else {}))
            authorized_rows=keep_allowed(rows,allowed)
            lookup("base_search",query,authorized_rows,variant=queries.index(query),top_k=10)
            if diagnostics:
                diagnostics.emit("retrieval",variant=queries.index(query),query_sha256=sha256(query.encode()).hexdigest(),
                                 returned=len(authorized_rows),sources=row_refs(authorized_rows,allowed))
            for rank,row in enumerate(authorized_rows,1):
                doc=row["document_id"]
                passages.setdefault(doc,row)
                scores[doc]=scores.get(doc,0)+1/(60+rank)
        intent=app.index.intent_for(full,**({"query_tensor":full_tensor} if enhanced else {}))
        trace_event("intent_call",status="returned",foundation_present=bool(intent.get("foundation")))
        base=[passages[doc] for doc in sorted(scores,key=lambda d:(-scores[d],d))[:10]]
    # SUN must consume original sense-specific recall before graph hydration.
    # The legacy scenario interceptor stays unchanged; no mutable resonance ranking.
    initial=base
    resonance=None
    section=None
    if sun:
        from cpu_llm.semantic_resonance import recall_for_sun
        initial,resonance=recall_for_sun(app,full,base,allowed=allowed,as_of=as_of)
    hits=_with_graph_paragraphs(app,full,initial,allowed=allowed,as_of=as_of,intent=intent)
    lookup("graph_hydration",full,hits)
    hits=keep_allowed(hits,allowed)
    if sun:
        from cpu_llm.semantic_hops import MAX_ROWS
        if overlay_rows is not None:
            # Preserve existing engine order and bytes even if hydration reorders.
            seeds={r["document_id"]:r for r in base}
            merged=dict(seeds)
            for row in hits:
                doc=row["document_id"]
                if doc in seeds and row["chunk_text"]!=seeds[doc]["chunk_text"]:
                    raise ValueError("overlay source changed")
                merged[doc]=row
            hits=list(merged.values())[:MAX_ROWS]
        else:
            hits=hits[:MAX_ROWS]
        from cpu_llm.compositional_semantics import enabled
        if enabled():
            from cpu_llm.semantic_section_scope import hydrate_section_candidates
            hits,section=hydrate_section_candidates(app,hits,allowed=allowed,as_of=as_of,limit=MAX_ROWS-len(hits))
            lookup("section_hydration",full,hits,status=section.get("status"))
            if diagnostics:
                diagnostics.emit("section_scope",**section)
        retained={r["document_id"] for r in hits}
        resonance["sources"]=[r for r in resonance["sources"] if r["document_id"] in retained]
        if diagnostics:
            diagnostics.emit("resonance_recall",**resonance)
    packet=relation_context(hits,intent.get("foundation"),allowed)
    if diagnostics:
        diagnostics.emit("retrieval_fusion",base=row_refs(base,allowed),expanded=row_refs(hits,allowed),
                         source_statements=len(packet.get("source_statements",[])),qualified_statements=len(packet.get("qualified_statements",[])))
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
        scenario_context=plan,scenario_retrieval=dict(base_ids=[r["document_id"] for r in base],strategy="original_engine_handoff" if overlay_rows is not None else "reciprocal_rank_fusion_top10"),passages=hits,related=[],answer_evidence=[],supporting_evidence=evidence,
        relation_context=packet,reply=dict(answer_status=status,text=(
            "I retrieved potentially relevant source passages, but cannot establish a decision from the supplied scenario and verified rules."
            if hits else "I could not retrieve relevant source evidence to establish a decision.")))
    if resonance is not None:
        result["scenario_retrieval"]["resonance"]=resonance
    if section is not None:
        result["scenario_retrieval"]["section_scope"]=section
    if semantic is not None:
        from cpu_llm.semantic_query_graph import align_candidates
        stored=graph.semantic_for_documents(hits,allowed=allowed) if graph is not None and hasattr(graph,"semantic_for_documents") and as_of is None else []
        trace_event("source_graph_call",status="returned",graphs=len(stored))
        semantic["stored_source_graphs"]=len(stored)
        semantic["stored_source_frames"]=sum(len(g["frames"]) for g in stored)
        semantic["advisory_alignments"]=align_candidates(semantic,stored,graph) if stored else []
        semantic["retrieval_variants"]=len(queries)
        result["semantic_query_graph"]=semantic
        if diagnostics:
            from cpu_llm.access import source_allowed
            by_doc={r['document_id']:sha256(r['chunk_text'].encode()).hexdigest() for r in hits}
            graphs=[]
            for g in stored:
                doc=g.get('document_id')
                if doc not in by_doc or not source_allowed(doc,allowed):
                    continue
                lc=g.get('logical_compilation') or {}
                graphs.append(dict(document_id=doc,source_sha256=by_doc[doc],current_hash=g.get('source_sha256')==by_doc[doc],
                                   frames=len(g.get('frames',[])),rule_candidates=len(lc.get('rules',[])),
                                   blocked=lc.get('blocked'),rejections=lc.get('blocked_reasons',{})))
            diagnostics.emit("source_graph",graphs=graphs[:40],alignments=len(semantic['advisory_alignments']))
    # SUN alone gets the advisory root projection of the already-read graph.
    # No extra index, model, proof call or modification of legacy retrieval.
    if enhanced and sun and getattr(app,"foundation",None) is not None:
        try:
            from cpu_llm.semantic_root_profile import build_root_profile
            result["semantic_root_profile"]=build_root_profile(semantic,question,plan["scenario"],stored,hits,
                app.foundation,allowed=allowed)
        except Exception as error:
            result["semantic_root_profile"]=dict(status="unavailable",error_kind=type(error).__name__,
                reasoning_admission=False,index_write=False)
    if enhanced and sun:
        try:
            from cpu_llm.semantic_language_plan import build_language_plan
            language=build_language_plan(question,plan["scenario"],semantic,stored,hits,scope=allowed,
                nlp=graph.semantic_parser() if graph is not None and hasattr(graph,"semantic_parser") else None)
            result["semantic_language_plan"]=language
            from cpu_llm.sun_deep_trace import relation_active,summary
            deep=relation_active()
            if deep is not None:
                node_plan=language.get("node_plan") or {}
                deep.emit("language_node_plan",grammar=language.get("grammar"),status=language.get("status"),
                    registered=node_plan.get("registry",[]),applied=[dict(node=n.get("node"),status=n.get("status")) for n in node_plan.get("readings",[])],
                    deferred=node_plan.get("deferred",[]),leaves=[dict(status=l.get("status"),atom=summary(l.get("atom"))) for l in language.get("leaves",[])],
                    lexical_phrases=len((language.get("lexicon") or {}).get("phrase_masks",[])),
                    relation_targets=[deep.word(t["query"]) for t in (language.get("relation_grounding") or {}).get("search_targets",[])])
            if diagnostics:
                diagnostics.emit("language_plan",status=language["status"],grammar=language["grammar"],
                    leaves=len(language["leaves"]),compiled_leaves=sum(bool(l["atom"]) for l in language["leaves"]),
                    phrase_masks=len(language["lexicon"]["phrase_masks"]),reference_candidates=len(language["references"]),
                    search_targets=len(language["search_targets"]))
        except Exception as error:
            result["semantic_language_plan"]=dict(status="unavailable",error_kind=type(error).__name__,
                reasoning_admission=False,promotion="blocked",index_write=False)
    contract=None
    if enhanced and sun and os.getenv("CPU_LLM_STIR_CONTRACT")=="1":
        try:
            from cpu_llm.semantic_contract import build
            contract=build(question,plan["scenario"],semantic,stored,hits,scope=allowed,
                           language=result.get("semantic_language_plan"),qualified=packet.get("qualified_statements",[]),
                           store=getattr(app,"foundation",None))
            result["semantic_contract"]=contract
            from cpu_llm.sun_deep_trace import trace_contract,trace_source_clauses
            trace_contract(contract,"initial")
            trace_source_clauses(hits,stored,"initial")
            if diagnostics:
                diagnostics.emit("semantic_contract",status=contract["status"],metrics=contract["metrics"],
                                 blockers=contract["blockers"],search_targets=len(contract["search_targets"]))
        except Exception as error:
            contract=None
            if diagnostics:
                diagnostics.emit("semantic_contract",status="unavailable",error_kind=type(error).__name__)
    if diagnostics:
        profile=result.get("semantic_root_profile") or {}
        diagnostics.emit("root_alignment",status=profile.get("status","not_invoked"),metrics=profile.get("metrics",{}))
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
        trace_event("condition_binding_call",status=binding.get("status"),proof_verified=binding.get("proof_verified",False))
        if diagnostics:
            diagnostics.emit("condition_binding",status=binding.get("status"),qualified_records=len(records),
                             proof_verified=binding.get("proof_verified",False),decision=binding.get("decision"))
        if os.getenv("CPU_LLM_LOGICAL_COMPILER")=="1" and enhanced:
            from cpu_llm.logical_binding import bind_compiled
            # Keep all old verified/contradictory decisions intact. The new
            # compiler handles uncovered language; also try unresolved goals
            # when a new event/permission/variable structure exists in source.
            new_structure=any(r["rule"]["variable"] or (r["rule"]["marker"]=="if" and r["rule"]["exceptions"]) or any(a[1].startswith("event:") for a in [r["rule"]["head"],*r["rule"]["premises"]])
                for g in stored for r in (g.get("logical_compilation") or {}).get("rules",[]))
            structured=bool((result.get("semantic_language_plan") or {}).get("conditional_query") or (result.get("semantic_language_plan") or {}).get("reference_binding"))
            if os.getenv("CPU_LLM_SUN_BLUEPRINT_COMPOSITION")=="1":
                from cpu_llm.semantic_blueprint_composition import enabled as composition_enabled
                if composition_enabled():structured=structured or any(g.get("structural_group") for g in stored)
            compile_eligible=binding["status"] in {"unsupported_grammar","unsupported_modality"} or (binding["status"]=="unresolved" and (new_structure or structured))
            if diagnostics:
                diagnostics.emit("compiler_gate",status="eligible" if compile_eligible else "not_invoked",binding_status=binding['status'],new_structure=new_structure)
            if compile_eligible:
                compiled_binding=bind_compiled(hits,stored,question,plan["scenario"],release=packet["foundation_release"],
                    scope=allowed,nlp=graph.semantic_parser() if graph is not None and hasattr(graph,"semantic_parser") else None,
                    **({"semantic_contract":contract} if contract is not None else {}))
                result["logical_compilation"]=compiled_binding
                trace_event("compiler_call",status=compiled_binding.get("status"),goal_status=(compiled_binding.get("logical_compiler") or {}).get("goal_status"),reason=(compiled_binding.get("logical_compiler") or {}).get("goal_diagnostic",{}).get("reason"))
                if diagnostics:
                    comp=compiled_binding.get('logical_compiler') or {}
                    diagnostics.emit("logical_admission",status=compiled_binding.get('status'),goal_status=comp.get('goal_status'),
                                     goal_reason=comp.get('goal_diagnostic'),candidate_reason=comp.get('candidate_diagnostic'),
                                     admitted_assumptions=comp.get('compiled_assumptions'),scenario_rejections=comp.get('scenario_rejection_counts'),
                                     stored_source_rejections=comp.get('stored_source_rejection_counts'),
                                     stored_rules=comp.get('stored_rule_candidates'),replayed_rules=comp.get('source_rules'),
                                     proof_verified=compiled_binding.get('proof_verified',False))
                if compiled_binding["proof_verified"] or compiled_binding["status"] in {"conflicting","conflicting_assumptions","conflicting_source_versions"}:
                    binding=compiled_binding
        language=result.get("semantic_language_plan") or {}
        if language.get("replayable") and not binding.get("proof_verified") and not binding.get("status","").startswith("conflicting"):
            try:
                from cpu_llm.semantic_language_plan import replay_separable_goals
                language["leaf_replays"]=replay_separable_goals(language,hits,stored,plan["scenario"],
                    release=packet["foundation_release"],scope=allowed,
                    nlp=graph.semantic_parser() if graph is not None and hasattr(graph,"semantic_parser") else None)
            except Exception as error:
                language["leaf_replays"]=[];language["replay_error_kind"]=type(error).__name__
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
            text+="".join(f"\n[{ref['document_id']}] {ref['quote']}" for e in binding["evidence"] for ref in (e.get("structural_group",{}).get("spans") or [e]))
            result.update(status=status,answer_status=status,answer=answer,
                answer_evidence=binding["evidence"],judgment=dict(outcome="verified_under_assumptions",verification="replayed_ground_rule_proof"),
                reply=dict(text=text,body=text,answer_status=status,answer_evidence=binding["evidence"]))
        elif binding["status"] in {"conflicting","conflicting_assumptions","conflicting_source_versions"}:
            result.update(status="conflicting",answer_status="conflicting",
                reply=dict(answer_status="conflicting",text="The supplied assumptions or retrieved rules conflict; no decision is established."))
    # Optional knowledge-directed second pass. Keep the first provider result
    # and every original answer/proof field intact; extra evidence is shadow only.
    if (sun and os.getenv("CPU_LLM_SEMANTIC_HOPS")=="1"
            and as_of is None and enhanced and result["answer_status"] in {"partial","insufficient_evidence"}
            and result.get("semantic_root_profile",{}).get("status")=="advisory_only"):
        try:
            from cpu_llm.semantic_hops import run_semantic_hops
            hop_rows,hop_receipt=run_semantic_hops(app,question,plan["scenario"],hits,
                result["semantic_root_profile"],result.get("logical_compilation") or result.get("condition_binding") or {},
                allowed=allowed,expand=_with_graph_paragraphs,language_plan=result.get("semantic_language_plan"),semantic=semantic,
                **({"semantic_contract":contract} if contract is not None else {}))
            refreshed=hop_receipt.pop("refreshed_semantic_contract",None)
            if refreshed is not None:
                result["semantic_contract"]=refreshed
            result["semantic_hops"]=hop_receipt
            result["passages"]=hop_rows
        except Exception as error:
            result["semantic_hops"]=dict(status="unavailable",error_kind=type(error).__name__,
                promotion="blocked",index_write=False,verified_candidate=False)
    if diagnostics:
        hops=result.get('semantic_hops') or {}
        diagnostics.emit("hop_summary",status=hops.get('status','not_invoked'),searches=len(hops.get('rounds',[])),
                         new_sources=len(hops.get('new_sources',[])),chain_statuses=[c.get('status') for c in hops.get('dynamic_chains',[])],
                         reviews=sum(len(c.get('readings',[])) for c in hops.get('dynamic_chains',[])),proof_verified=hops.get('verified_candidate',False))
        diagnostics.emit("verification",status=result['answer_status'],proof_verified=(result.get('condition_binding') or {}).get('proof_verified',False),promotion='blocked')
        # Keep per-query counts, but export only refs in the final authorized
        # candidate union (initial ranks may have been dropped by fusion).
        final_ids={r['document_id'] for r in result['passages']}
        for event in diagnostics.events:
            for field in ('sources','base','expanded','graphs'):
                if field in event:
                    event[field]=[r for r in event[field] if r['document_id'] in final_ids]
        result['semantic_diagnostics']=diagnostics.public()
    if result["answer_status"]=="partial":
        result.update(incomplete=True,stop_reason="condition_binding_unresolved")
    if context is not None:
        result.update(caller_id=context.caller_id,request_id=context.request_id)
    return result


"""Bounded SUN knowledge-directed retrieval over existing index and verifier.

A draft law or a root relationship selects a search target, never a premise.
Only existing source-backed compiler/verifier may establish a candidate proof.
This module is request-local and cannot change the original engine response.
"""
from collections import deque
from hashlib import sha256
import re
import os
from time import monotonic

from cpu_llm.access import source_allowed
from cpu_llm.semantic_resonance import recall_for_sun, MAX_HOP

SCHEMA = "sun-logic-hops-v1"
MAX_ROUNDS = 2
MAX_SEARCHES = 4
MAX_NEW_ROWS = 12
MAX_ROWS = 40
TOP_K = 4
MAX_SECONDS = 10
_SAFE = re.compile(r"^[\w .,'-]{1,160}$", re.UNICODE)


def _phrase(value):
    if not isinstance(value, str) or value.startswith("@"):
        return ""
    value = " ".join(value.replace("_", " ").strip().split())
    return value if _SAFE.fullmatch(value) else ""


def _atom_query(atom):
    if not isinstance(atom, (list, tuple)) or len(atom) != 5:
        return ""
    subject, predicate, obj, negative, modality = atom
    if isinstance(predicate, str) and predicate.startswith("event:"):
        parts = predicate.split(":")
        predicate = parts[1] if len(parts) == 3 else ""
    terms = [_phrase(subject), "not" if negative else "", _phrase(predicate), _phrase(obj)]
    if not terms[2] or not (terms[0] or terms[3]):
        return ""
    return " ".join(t for t in terms if t)


def _obligations(binding):
    known = {tuple(a["atom"]) for a in binding.get("assumptions", []) if a.get("atom")}
    for rule in binding.get("candidate_obligations", [])[:16]:
        for atom in rule.get("premises", []):
            if tuple(atom) not in known and (query := _atom_query(atom)):
                yield dict(kind="proof_obligation",query=query,
                           premise=list(atom),reasoning_admission=False)
    from cpu_llm.modal_binding import enabled as modal_binding_enabled
    if modal_binding_enabled():
        for target in binding.get("modal_search_targets",[])[:1]:
            if target.get("kind")=="modal_sense_evidence" and target.get("reasoning_admission") is False:
                yield target
    for target in binding.get("contextual_search_targets", [])[:2]:
        if target.get("kind")=="contextual_role_binding" and target.get("reasoning_admission") is False:
            yield target


def _foundation_tasks(root, store):
    """Directed edge paths and draft-law search hints, not new facts."""
    seeds = []
    for frame in root.get("query_frames", []):
        for c in frame.get("concept_candidates", []):
            if c.get("id") and c["id"] not in seeds:
                seeds.append(c["id"])
    frontier = list(seeds[:8])
    visited = set(frontier)
    edges_seen = set()
    for depth in (1, 2):
        upcoming = []
        for concept in frontier:
            for edge in store.neighbors(concept, limit=8):
                triple = (edge["subject"],edge["predicate"],edge["object"])
                # Follow causal/physical effect direction; reverse lookup may
                # find a cause but cannot manufacture the opposite implication.
                if triple in edges_seen or triple[0] != concept:
                    continue
                edges_seen.add(triple)
                query = " ".join(_phrase(v) for v in triple)
                if query.strip():
                    yield dict(kind="foundation_edge",query=query,depth=depth,
                               edge=dict(subject=triple[0],predicate=triple[1],object=triple[2]),
                               reasoning_admission=False)
                if triple[2] not in visited:
                    visited.add(triple[2])
                    upcoming.append(triple[2])
        frontier = upcoming[:8]
    for r in store.rule_candidates(seeds[:8],limit=3):
        query = " ".join(_phrase(v) for v in r["concepts"])
        if query.strip():
            yield dict(kind="foundation_law",query=query,rule_id=r["id"],law_status=r["status"],
                       conditions=list(r.get("conditions",[])),reasoning_admission=False)


def _root_tasks(root):
    for frame in sorted(root.get("query_frames", []),key=lambda f:f.get("origin")!="query_goal"):
        roots=frame.get("root_predicate_candidates",[])[:2]
        roles=[_phrase(r.get("text")) for r in frame.get("roles",[])[:2]]
        for predicate in roots:
            if any(roles) and _phrase(predicate):
                query=" ".join(v for v in [*roles,_phrase(predicate)] if v)
                yield dict(kind="root_relation",query=query,root=predicate,
                           reasoning_admission=False)


def _proof_valid(proof, rows, scope):
    if not proof.get("proof_verified"):
        return False
    if proof.get("status") not in {"verified_under_assumptions","verified_conditional"}:
        return False
    texts={r["document_id"]:r["chunk_text"] for r in rows}
    evidence=proof.get("evidence") or []
    if not evidence:
        return False
    for e in evidence:
        doc=e.get("document_id")
        text=texts.get(doc)
        start,end=e.get("start"),e.get("end")
        if (text is None or not source_allowed(doc,scope) or type(start) is not int or type(end) is not int
            or not 0<=start<end<=len(text) or text[start:end]!=e.get("quote")
            or sha256(text.encode()).hexdigest()!=e.get("source_sha256")):
            return False
        if "structural_group" in e:
            from cpu_llm.semantic_blueprint_composition import checked_source
            if not checked_source(e,texts):return False
    return True


def _causal_panel(root, rows, scope, store):
    """Reuse the existing conceptual causal node for explicit causal goals.

    Source-declared paths are advisory connectivity, not a physical law,
    probability, counterfactual, or proof. Do not infer identity/reverse edges.
    """
    for frame in root.get("query_frames", []):
        if (frame.get("origin")!="query_goal" or frame.get("lemma")!="cause"
                or frame.get("root_predicate_candidates")!=["causes"] or frame.get("modal_candidates")
                or frame.get("scope_candidates")):
            continue
        roles={r["role"]:r for r in frame.get("roles",[]) if r.get("role") in {"nsubj","dobj","obj"}}
        sub=roles.get("nsubj")
        obj=roles.get("dobj") or roles.get("obj")
        if not sub or not obj or any(r.get("reference_status")=="unresolved_reference_or_possessive" for r in (sub,obj)):
            continue
        from cpu_llm.knowledge_graph import extract_facts
        from cpu_llm.semantic_foundation import relation_context
        from cpu_llm.reasoning_context import ReasoningContext
        candidates=[]
        for row in rows:
            if not source_allowed(row["document_id"],scope):
                continue
            facts=[dict(subject=f.subject,relation=f.relation,object=f.object,sentence=f.sentence)
                   for f in extract_facts(row["document_id"],row["chunk_text"],foundation=store) if f.relation=="causes"]
            if facts:
                candidates.append(dict(row,graph_evidence=facts))
        packet=relation_context(candidates,{"release":store.release},scope)
        reasoning=ReasoningContext(rows=rows,scope=scope,relation_context=packet,max_calls=1)
        panel=reasoning.advise(sub["text"],"causes",obj["text"])
        # Preserve evidence underlying the node's connectivity diagnostic,
        # not just direct goal-matching statements.
        return dict(status="advisory_only",promotion="blocked",
                    source_statements=reasoning.relation_context["source_statements"],
                    node_readings=panel["nodes"])
    return None


def retrieve_semantic_target(app, question, scenario, task, *, scope, prior, expand, limit, round_no):
    """One candidate-only lookup for trusted reasoning orchestration.

    The caller owns the shared hop/time/row budget. No facts or decisions
    are admitted here. Every caller must use the original scoped verifier.
    """
    from cpu_llm.sun_deep_trace import lookup,event as trace_event
    query=task["query"]
    if (task.get("reasoning_admission") is not False or not isinstance(query,str)
            or not query.strip() or len(query)>500 or app.guard.check(query).decision!="allow"):
        return [],dict(status="guard_or_invalid_target",sources=[],index_write=False,promotion="blocked"),0
    graph=app.knowledge_graph
    refs=[]
    if task["kind"] in {"kb_lexicon_lookup","semantic_blueprint_lookup"}:
        refs=(graph.blueprint_candidates(task,allowed=scope,limit=TOP_K) if task["kind"]=="semantic_blueprint_lookup" else graph.lexicon_candidates(query,allowed=scope,limit=TOP_K))
        expected={r["document_id"]:r["source_sha256"] for r in refs
                  if source_allowed(r["document_id"],scope)}
        hydrated=app.index.current_chunks_by_ids(list(expected)) if expected else []
        hits=[r for r in hydrated if r.get("document_id") in expected and
              isinstance(r.get("chunk_text"),str) and sha256(r["chunk_text"].encode()).hexdigest()==expected[r["document_id"]]]
    elif scope is None:
        hits=app.index.search(query,top_k=TOP_K,as_of=None)
    else:
        hits=app.index.search_allowed(query,set(scope),top_k=TOP_K,as_of=None)
    hits=[r for r in hits if source_allowed(r.get("document_id",""),scope)]
    lookup("hop_search",query,hits,round=round_no,task_kind=task["kind"],top_k=TOP_K)
    # Keep the original question/scenario attached to the target so
    # ambiguous foundation aliases do not drive context-free activation.
    activation=" ".join((question, scenario, query))
    if app.guard.check(activation).decision=="allow":
        hits,resonance=recall_for_sun(app,activation,hits,allowed=scope,
            prior=prior,limit=limit)
    else:
        resonance=dict(status="guard_blocked",sources=[],index_write=False,promotion="blocked")
    intent=app.index.intent_for(query)
    trace_event("hop_intent_call",round=round_no,status="returned")
    hits=expand(app,query,hits,allowed=scope,as_of=None,intent=intent)
    lookup("hop_graph_hydration",query,hits,round=round_no)
    return [r for r in hits if source_allowed(r.get("document_id",""),scope)],resonance,len(refs)


def run_semantic_hops(app, question, scenario, rows, root, binding, *, allowed, expand, verify=None, language_plan=None, semantic=None, semantic_contract=None):
    """Use existing VectorPrism, graph hydration, and logical binding.

    `expand` is the existing graph-aware retrieval helper; `verify` defaults
    to the existing independently replayed compiler. No direct SQL access.
    """
    from cpu_llm.sun_deep_trace import lookup,event as trace_event,relation_active,trace_contract,trace_source_clauses
    base = list(rows)
    receipt=dict(schema=SCHEMA,status="no_targets",promotion="blocked",index_write=False,
                 rounds=[],new_sources=[],verified_candidate=False,proof_status=None,
                 foundation_release=app.foundation.release)
    if binding.get("proof_verified") or binding.get("status","").startswith("conflicting"):
        receipt["status"]="protected_existing_binding"
        return base,receipt
    if len(base)>=MAX_ROWS:
        receipt["status"]="row_budget"
        return base,receipt
    scope=allowed
    by_id={}
    for row in base:
        doc,text=row.get("document_id"),row.get("chunk_text")
        if not isinstance(doc,str) or not isinstance(text,str) or not source_allowed(doc,scope):
            receipt["status"]="invalid_seed_scope";return base,receipt
        if doc in by_id and by_id[doc]["chunk_text"]!=text:
            receipt["status"]="conflicting_seed";return base,receipt
        by_id[doc]=row
    graph=app.knowledge_graph
    current_contract=semantic_contract
    if current_contract is not None:
        from cpu_llm.semantic_contract import validate
        if not validate(current_contract,question,scenario,base,scope):
            current_contract=None
    if verify is None:
        from cpu_llm.logical_binding import bind_compiled
        def verify(current,stored):
            return bind_compiled(current,stored,question,scenario,release=app.foundation.release,
                                 scope=scope,nlp=graph.semantic_parser(),**({"semantic_contract":current_contract} if current_contract is not None else {}))
    used={" ".join(question.casefold().split())," ".join((question+" "+scenario).casefold().split())}
    foundation=list(_foundation_tasks(root,app.foundation))
    edges=[t for t in foundation if t["kind"]=="foundation_edge"]
    laws=[t for t in foundation if t["kind"]=="foundation_law"]
    roots=list(_root_tasks(root))
    # Reserve opportunities for law and root-relation searches, not just
    # every neighboring edge. Verified obligations always have priority.
    language_targets=(language_plan or {}).get("search_targets",[])[:2]
    # Explicit contextual language targets precede ambiguous free-standing
    # foundation law aliases. Proof obligations remain highest priority.
    from cpu_llm.kb_lexicon_index import enabled as lexical_index_enabled,terms as lexical_terms
    lexical_query=" ".join(lexical_terms(question+" "+scenario)) if lexical_index_enabled() else ""
    lexical_task=([dict(kind="kb_lexicon_lookup",query=lexical_query,reasoning_admission=False)]
                  if lexical_query and callable(getattr(graph,"lexicon_candidates",None))
                  and callable(getattr(app.index,"current_chunks_by_ids",None)) else [])
    relation_targets=(language_plan or {}).get("relation_grounding",{}).get("search_targets",[])[:2]
    contract_targets=(current_contract or {}).get("search_targets",[])[:2]
    blueprint_targets=[]
    if os.getenv("CPU_LLM_SUN_BLUEPRINT")=="1" and callable(getattr(graph,"blueprint_candidates",None)) and callable(getattr(app.index,"current_chunks_by_ids",None)):
        from cpu_llm.semantic_blueprint import enabled as blueprint_enabled
        if blueprint_enabled():blueprint_targets=((current_contract or {}).get("semantic_blueprint") or {}).get("search_targets",[])[:1]
    pending=deque([*_obligations(binding),*contract_targets,*blueprint_targets,*language_targets,*relation_targets,*lexical_task,*edges[:1],*laws[:1],*roots[:1],
                   *edges[1:],*laws[1:],*roots[1:]])
    deadline=monotonic()+MAX_SECONDS
    searches=0
    trace_enabled=os.getenv("CPU_LLM_SUN_TRACE")=="1"
    for round_no in range(1,MAX_ROUNDS+1):
        fresh=[]
        while pending and searches<min(MAX_SEARCHES,round_no*2) and len(receipt["new_sources"])<MAX_NEW_ROWS:
            if monotonic()>=deadline:
                receipt["status"]="time_budget";return list(by_id.values()),receipt
            task=pending.popleft()
            deep=relation_active()
            if deep is not None:deep.emit("hop_task_selected",round=round_no,kind=task["kind"],query=deep.word(task["query"]),pending=len(pending))
            query=task["query"]
            key=" ".join(query.casefold().split())
            if task["kind"]=="kb_lexicon_lookup":key="kb-lexicon:"+key
            if task["kind"]=="semantic_blueprint_lookup":key="blueprint:"+task["signature"]+":"+key
            if not key or len(query)>500 or key in used or app.guard.check(query).decision!="allow":
                continue
            used.add(key)
            searches+=1
            hits,resonance,postings=retrieve_semantic_target(app,question,scenario,task,
                scope=scope,prior=by_id.values(),expand=expand,round_no=round_no,
                limit=min(MAX_HOP,MAX_ROWS-len(by_id),MAX_NEW_ROWS-len(receipt["new_sources"])))
            new=[]
            for hit in hits:
                doc,text=hit.get("document_id"),hit.get("chunk_text")
                if not isinstance(doc,str) or not isinstance(text,str) or not text or not source_allowed(doc,scope):
                    continue
                if doc in by_id:
                    if by_id[doc]["chunk_text"]!=text:
                        receipt["status"]="conflicting_source_version"
                        receipt["verified_candidate"]=False
                        return list(by_id.values()),receipt
                    continue
                if len(by_id)>=MAX_ROWS or len(receipt["new_sources"])>=MAX_NEW_ROWS:
                    break
                by_id[doc]=hit
                fresh.append(doc)
                new.append(dict(document_id=doc,source_sha256=sha256(text.encode()).hexdigest()))
                receipt["new_sources"].append(new[-1])
            retained={r["document_id"] for r in new}
            resonance["sources"]=[r for r in resonance["sources"] if r["document_id"] in retained]
            receipt["rounds"].append(dict(round=round_no,task=task,new_sources=new,resonance=resonance))
            if task["kind"]=="semantic_blueprint_lookup":trace_event("blueprint_lookup",round=round_no,postings=postings,hydrated=len(hits),new_sources=len(new),reasoning_admission=False)
        if not fresh and os.getenv("CPU_LLM_SEMANTIC_CHAIN")!="1":
            if not pending or searches>=MAX_SEARCHES:
                break
            continue
        if monotonic()>=deadline:
            receipt["status"]="time_budget";break
        current=list(by_id.values())
        checked=binding
        if fresh:
            stored=graph.semantic_for_documents(current,allowed=scope)
            trace_event("hop_source_graph_call",round=round_no,graphs=len(stored))
            trace_source_clauses(current,stored,"hop")
            if current_contract is not None:
                from cpu_llm.semantic_contract import build
                try:
                    qualified=[r for source in current_contract["group_b"] for r in source["qualified_audit"]]
                    current_contract=build(question,scenario,semantic,stored,current,scope=scope,language=language_plan,
                                           qualified=qualified,store=app.foundation)
                    receipt["refreshed_semantic_contract"]=current_contract
                    trace_contract(current_contract,"hop")
                    receipt.setdefault("contract_rebindings",[]).append(dict(round=round_no,contract_sha256=current_contract["contract_sha256"],
                        metrics=current_contract["metrics"],blockers=current_contract["blockers"],reasoning_admission=False))
                    trace_event("hop_contract_rebinding",round=round_no,sources=current_contract["metrics"]["sources"])
                except Exception as error:
                    current_contract=None
                    receipt.setdefault("contract_rebindings",[]).append(dict(round=round_no,status="unavailable",
                        error_kind=type(error).__name__,reasoning_admission=False))
            from cpu_llm.semantic_relation_grounding import enabled as grounding_enabled,build as ground
            if grounding_enabled() and semantic is not None:
                refreshed=ground(question,scenario,semantic,stored,current,scope=scope)
                receipt.setdefault("relation_rebindings",[]).append(dict(round=round_no,**refreshed))
                for target in reversed(refreshed["search_targets"]):
                    pending.appendleft(target)
                trace_event("hop_relation_rebinding",round=round_no,candidates=len(refreshed["candidates"]))
        # Reuse the current proof compiler; it independently replays source
        # spans, checks source-scope completeness and calls existing nodes.
        # No need to recompile an already unparseable question.
        if fresh and binding.get("goal") is not None:
            checked=verify(current,stored)
            receipt["proof_status"]=checked.get("status")
            trace_event("hop_proof_call",round=round_no,status=checked.get("status"),proof_verified=checked.get("proof_verified",False))
            if trace_enabled:
                receipt.setdefault("proof_checks",[]).append(dict(round=round_no,status=checked.get('status'),
                    proof_verified=checked.get('proof_verified',False),compiler=checked.get('logical_compiler',{}),
                    obligations=checked.get('candidate_obligations',[])))
            if checked.get("status","").startswith("conflicting"):
                receipt["status"]="conflicting";return current,receipt
            if _proof_valid(checked,current,scope):
                receipt.update(status="verified_shadow_candidate",verified_candidate=True,
                               proof=checked)
                return current,receipt
            # Next search is driven by actual missing proof premises, not
            # free-form self-generated conclusions.
            for task in reversed(list(_obligations(checked))):
                pending.appendleft(task)
        if not fresh or binding.get("goal") is None:
            trace_event("hop_proof_skipped",round=round_no,reason="uncompiled_goal" if binding.get("goal") is None else "no_new_evidence")
        if trace_enabled and (not fresh or binding.get("goal") is None):
            receipt.setdefault("proof_checks",[]).append(dict(round=round_no,status="not_invoked",
                reason="uncompiled_goal" if binding.get("goal") is None else "no_new_evidence"))
        # Dynamic relation composition and existing conceptual nodes can
        # nominate the next missing link, not an asserted premise. The original
        # obligation queue keeps precedence and the same hard search limits.
        if os.getenv("CPU_LLM_SEMANTIC_CHAIN")=="1" and monotonic()<deadline:
            try:
                from cpu_llm.semantic_chain import run_dynamic_chain
                # Use the appliance's existing dense-core encoder only for
                # role-aligned source pairs. No external model or extra index.
                encode=None
                pipeline=getattr(app.index,"pipeline",None)
                if pipeline is not None and callable(getattr(pipeline,"encode_texts",None)):
                    from cpu_llm.reasoning_recovery import dense_encoder
                    encode=dense_encoder(pipeline)
                chain=run_dynamic_chain(current,root,scope=scope,store=app.foundation,deadline=deadline,encode=encode)
                receipt.setdefault("dynamic_chains",[]).append(dict(round=round_no,**chain))
                trace_event("dynamic_chain",round=round_no,status=chain.get("status"),goal_rejections=chain.get("goal_rejections",{}),readings=len(chain.get("readings",[])))
                obligations=list(_obligations(checked)) if binding.get("goal") is not None else []
                for target in reversed(chain.get("search_targets",[])):
                    pending.appendleft(target)
                for target in reversed(obligations):
                    pending.appendleft(target)
            except Exception as error:
                receipt.setdefault("dynamic_chains",[]).append(dict(round=round_no,status="unavailable",
                    error_kind=type(error).__name__,promotion="blocked",index_write=False))
        if not pending or searches>=MAX_SEARCHES or len(receipt["new_sources"])>=MAX_NEW_ROWS:
            break
    if receipt["new_sources"] and monotonic()<deadline:
        try:
            panel=_causal_panel(root,list(by_id.values()),scope,app.foundation)
            if panel is not None:
                receipt["causal_panel"]=panel
        except Exception as error:
            receipt["causal_panel"]=dict(status="unavailable",error_kind=type(error).__name__,promotion="blocked")
    if receipt["status"]!="time_budget":
        receipt["status"]="expanded_unresolved" if receipt["new_sources"] else "no_new_evidence" if searches else "no_targets"
    return list(by_id.values()),receipt

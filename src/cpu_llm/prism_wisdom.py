"""Bounded Group D: proof-backed conditional assessment over validated SUN.

No new retrieval, inference engine, score or knowledge write. The ordinary
engine and SUN proof checker remain authoritative. Only the trusted SUN
boundary may pass a freshly validated candidate into assess().
"""
from hashlib import sha256
import json
import os
from time import monotonic

from cpu_llm.access import source_allowed
from cpu_llm.semantic_atoms import negate
from cpu_llm.conditional_realization import render_outcome,audit_render
from cpu_llm.source_ids import is_paragraph_id, prefix_of

SCHEMA="prism-wisdom-v1"
FLAG="CPU_LLM_PRISM_WISDOM"
MAX_ROWS=40
MAX_STEPS=32
MAX_BRANCHES=4
MAX_TASKS=8
_CONFLICT={"conflicting","conflicting_assumptions","conflicting_source_versions","conflicting_source_version","conflicting_seed"}
_INCOMPLETE={"time_budget","row_budget","budget_exhausted","unavailable","provider_unavailable","provider_error","not_configured","unresolved_source_language"}

def enabled():
    return os.getenv(FLAG)=="1"

def _digest(obj):
    return sha256(json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode()).hexdigest()

def _atom(value):
    if (not isinstance(value,(list,tuple)) or len(value)!=5 or
        any(not isinstance(value[i],str) or not value[i] for i in (0,1,2,4)) or type(value[3]) is not bool):
        raise ValueError("invalid atom")
    return tuple(value)

def _receipt(status,*,request_id=None,release=None,snapshot=None,**extra):
    return dict(schema=SCHEMA,status=status,mode="shadow",promotion="blocked",index_write=False,
                reasoning_admission=False,request_id=request_id,foundation_release=release,
                group_b_snapshot=snapshot,outcomes=[],research_tasks=[],rendered_text=None,
                budget=dict(additional_searches=0,additional_node_calls=0),**extra)

def _ref(source,rows,release):
    doc=source.get("document_id");text=rows.get(doc)
    a,b=source.get("start"),source.get("end")
    if (not isinstance(text,str) or type(a) is not int or type(b) is not int or not 0<=a<b<=len(text)
        or text[a:b]!=source.get("quote") or sha256(text.encode()).hexdigest()!=source.get("source_sha256")
        or source.get("foundation_release")!=release):
        raise ValueError("source mismatch")
    before=text[:a].rstrip()
    if before and before[-1] not in ".!?": 
        # A newline is also a sentence/paragraph boundary.
        if not text[:a].rstrip(" \t\r").endswith("\n"):raise ValueError("cropped source")
    group=None
    if "structural_group" in source:
        from cpu_llm.semantic_blueprint_composition import checked_source
        group=checked_source(source,rows)
        if not group:raise ValueError("invalid structural group")
    elif not text[a:b].endswith("."):raise ValueError("incomplete source")
    result={k:source[k] for k in ("document_id","start","end","quote","source_sha256","foundation_release")}
    if group is not None:result["structural_group"]=group
    result["evidence_id"]=_digest(result)
    return result

def _rule_key(rule):
    return (_atom(rule["head"]),tuple(_atom(a) for a in rule["premises"]),tuple(_atom(a) for a in rule["exceptions"]))

def _recompile(source,rows,release,entities,nlp):
    ref=_ref(source,rows,release)
    if source.get("compiler"):
        from cpu_llm.logical_compiler import SCHEMA as COMPILER,compile_rules,instantiate
        if source["compiler"]!=COMPILER:raise ValueError("compiler version mismatch")
        if "structural_group" in ref:
            from cpu_llm.semantic_blueprint_composition import replay
            rules=replay(ref["structural_group"],rows,nlp)
        else:rules=compile_rules(ref["quote"],nlp)
        if not rules:raise ValueError("source replay unavailable")
        return ref,[_rule_key(r) for rule in rules for r in instantiate(rule,entities)],"logical"
    from cpu_llm.semantic_query_graph import source_clause
    rule=source_clause(ref["quote"],enhanced=True)
    if rule is None:raise ValueError("source replay unavailable")
    return ref,[_rule_key(rule)],"ground"

def _request(question,scenario,mode,nlp):
    if mode=="logical":
        from cpu_llm.logical_compiler import compile_prompt
        p=compile_prompt(question,scenario,nlp)
        if p.get("goal") is None or p.get("blocked"):raise ValueError("uncompiled A")
        assumptions={_atom(a["atom"]) for a in p["assumptions"]}
        condition=p.get("conditional_query")
        asked={_atom(condition["condition"]["atom"])} if condition else set()
        return _atom(p["goal"]),assumptions,asked
    from cpu_llm.semantic_query_graph import prompt_graph
    p=prompt_graph(question,scenario)
    if p.get("goal") is None or p.get("assumptions") is None:raise ValueError("uncompiled A")
    return _atom(p["goal"]),{_atom(a["atom"]) for a in p["assumptions"]},set()

def _declared(binding):
    return {_atom(a["atom"]) for a in binding.get("assumptions",[])}

def _replay(branch,*,binding,question,scenario,rows,release,nlp,deadline,conditional):
    steps=branch.get("proof") or []
    if not 1<=len(steps)<=MAX_STEPS:raise ValueError("proof budget or missing steps")
    mode="logical" if steps[0].get("source",{}).get("compiler") else "ground"
    goal,assumed,asked=_request(question,scenario,mode,nlp)
    if goal!=_atom(binding["goal"]) or _declared(binding)!=assumed|asked:
        raise ValueError("A binding mismatch")
    conditions=tuple(_atom(a) for a in branch.get("sufficient_conditions",[])) if conditional else ()
    if (conditional and (not conditions or len(conditions)>8 or len(set(conditions))!=len(conditions))) or (not conditional and asked):
        raise ValueError("conditional shape")
    if asked and set(conditions)!=asked:raise ValueError("asked condition changed")
    known=assumed|set(conditions)
    if any(negate(a) in known for a in known):raise ValueError("conflicting hypothetical")
    entities={goal[0],*(a[0] for a in known)}-{"@bound:individual","@request:group"}
    if len(entities)>24:raise ValueError("entity budget")
    decision=branch.get("decision")
    if decision not in {"yes","no"}:raise ValueError("invalid decision")
    target=goal if decision=="yes" else negate(goal)
    if target in known:raise ValueError("assumption-only proof")
    refs=[];lineage=[];namespaces=set();all_premises=set()
    declared_refs={_ref(e,rows,release)["evidence_id"] for e in branch.get("evidence",[])}
    for step in steps:
        if monotonic()>=deadline:raise TimeoutError("wisdom replay budget")
        ref,options,actual_mode=_recompile(step["source"],rows,release,entities,nlp)
        if actual_mode!=mode or ref["evidence_id"] not in declared_refs:raise ValueError("unbound source evidence")
        doc=ref["document_id"];namespaces.add(prefix_of(doc) if is_paragraph_id(doc) else doc)
        if len(namespaces)!=1:raise ValueError("cross-source identity")
        key=_rule_key(step);head,premises,exceptions=key
        if key not in options or not set(premises)<=known or any(e in known or negate(e) not in known for e in exceptions):
            raise ValueError("proof step mismatch")
        known.add(head);all_premises.update(premises)
        if negate(head) in known:raise ValueError("conflicting proof")
        if ref not in refs:refs.append(ref)
        lineage.append(dict(head=list(head),premises=[list(p) for p in premises],
                            exceptions=[list(e) for e in exceptions],evidence_id=ref["evidence_id"]))
    if monotonic()>=deadline:raise TimeoutError("wisdom replay budget")
    if target not in known or not lineage or _atom(lineage[-1]["head"])!=target:
        raise ValueError("proof does not derive goal")
    if not asked and not set(conditions)<=all_premises:
        raise ValueError("unlicensed condition")
    outcome=dict(classification="verified_conditional" if conditional else "verified",
                 conclusion=list(target),conditions=[list(a) for a in conditions],
                 asked_conditions=[list(a) for a in sorted(asked)],
                 scenario_assumptions=[list(a) for a in sorted(assumed)],
                 evidence=refs,lineage=lineage,proof_scope="retrieved_subset",
                 independent_source_count="not_established",
                 distinct_source_excerpts=len({sha256(e["quote"].encode()).hexdigest() for e in refs}))
    surface=render_outcome(outcome)
    outcome["rendered_text"]=surface if surface and audit_render(outcome,surface) else None
    outcome["rendering_status"]="audited_construction" if outcome["rendered_text"] else "structured_only"
    return outcome

def _unknown_tasks(binding,rows,release,question,scenario,nlp,deadline):
    """Only proof-critical premises from exact checked candidate rule spans."""
    if not binding.get("goal"):return []
    goal=_atom(binding["goal"]);tasks=[];seen=set()
    obligations=binding.get("candidate_obligations",[])[:MAX_STEPS]
    for item in obligations:
        if monotonic()>=deadline or len(tasks)>=MAX_TASKS:break
        try:
            head=_atom(item["head"])
            if head not in (goal,negate(goal)):continue
            mode="logical" if item["source"].get("compiler") else "ground"
            original,known,asked=_request(question,scenario,mode,nlp)
            if original!=goal or _declared(binding)!=known|asked:continue
            known|=asked
            entities={goal[0],*(a[0] for a in known)}-{"@bound:individual","@request:group"}
            if len(entities)>24:continue
            ref,options,_=_recompile(item["source"],rows,release,entities,nlp)
            premises=tuple(_atom(a) for a in item["premises"])
            if not any(h==head and ps==premises for h,ps,_ in options):continue
            if any(negate(p) in known for p in premises):continue
            for p in premises:
                if p in known or p in seen or len(tasks)>=MAX_TASKS:continue
                seen.add(p)
                tasks.append(dict(kind="missing_premise",atom=list(p),source_refs=[ref],
                                  authority="retrieval_only",status="unresolved"))
        except (ValueError,TypeError,KeyError,AttributeError):continue
    return tasks

def assess(candidate,validated,*,question,scenario,scope,request_id,release,nlp=None):
    """Run only on same-request, previously boundary-validated SUN output.

    No fresh search/reasoning-node allowance; bounded independent proof
    slice replay and deterministic shadow rendering. Does not promote.
    """
    base=dict(request_id=request_id,release=release)
    if validated.get("status") not in {"candidate_ready","no_evidence"}:
        return _receipt("incomplete",**base,stop_reason=validated.get("status","invalid_candidate"))
    rows={}
    for row in candidate.get("passages",[]):
        doc,t=row.get("document_id"),row.get("chunk_text")
        if (not isinstance(doc,str) or not isinstance(t,str) or not source_allowed(doc,scope)
            or (doc in rows and rows[doc]!=t)):
            return _receipt("incomplete",**base,stop_reason="invalid_snapshot")
        rows[doc]=t
    if len(rows)>MAX_ROWS or set(rows)!=set(validated.get("source_ids",[])):
        return _receipt("incomplete",**base,stop_reason="snapshot_budget_or_mismatch")
    base["snapshot"]=_digest(sorted((d,sha256(t.encode()).hexdigest()) for d,t in rows.items()))
    trace=validated.get("trace") or {}
    direct=trace.get("condition_binding") or {}
    logical=trace.get("logical_compilation") or {}
    hops=trace.get("semantic_hops") or {}
    if any(b.get("status") in _CONFLICT for b in (direct,logical,hops)):
        return _receipt("conflicting",**base,stop_reason="upstream_conflict")
    deadline=monotonic()+1.0  # cooperative CPU check, no extra node/search call
    binding=direct if validated.get("verifier_replayed_candidate") and direct.get("proof_verified") else None
    if binding is None and hops.get("verified_candidate") and (hops.get("proof") or {}).get("proof_verified"):
        binding=hops["proof"]
    if binding is None:
        tasks=_unknown_tasks(logical or direct,rows,release,question,scenario,nlp,deadline)
        result=_receipt("incomplete" if any(b.get("status") in _INCOMPLETE for b in (direct,logical,hops)) else "unknown",
                        **base,stop_reason="no_verified_conclusion")
        # Request-local semantic gaps can guide additional research; no new
        # conclusion, no new search, no missing premise asserted as true.
        contract=trace.get("semantic_contract") or {}
        from cpu_llm.semantic_contract import validate
        targets=contract.get("search_targets",[]) if validate(contract,question,scenario,[dict(document_id=d,chunk_text=t) for d,t in rows.items()],scope) else []
        for target in targets:
            if len(tasks)>=MAX_TASKS:break
            if target.get("reasoning_admission") is False:
                tasks.append(dict(kind="semantic_goal_research",query=target["query"],
                    authority="retrieval_only",status="unresolved"))
        result["research_tasks"]=tasks
        return result
    conditional=binding.get("status")=="verified_conditional"
    if conditional and not (binding.get("conditional_implication_only") is True and binding.get("decision")=="conditional"):
        return _receipt("incomplete",**base,stop_reason="invalid_conditional")
    if not conditional and binding.get("status")!="verified_under_assumptions":
        return _receipt("incomplete",**base,stop_reason="invalid_proof_status")
    branches=binding.get("branches",[]) if conditional else [binding]
    if not 1<=len(branches)<=MAX_BRANCHES or sum(len(b.get("proof",[])) for b in branches)>MAX_STEPS:
        return _receipt("incomplete",**base,stop_reason="proof_budget")
    try:
        outcomes=[_replay(b,binding=binding,question=question,scenario=scenario,rows=rows,release=release,
                          nlp=nlp,deadline=deadline,conditional=conditional) for b in branches]
    except (ValueError,KeyError,TypeError,AttributeError,TimeoutError):
        return _receipt("incomplete",**base,stop_reason="independent_replay_failed")
    result=_receipt("verified_conditional" if conditional else "verified",**base,stop_reason="proof_replayed")
    result["outcomes"]=outcomes
    seen=set()
    for o in outcomes:
        asked={tuple(a) for a in o["asked_conditions"]}
        for condition in o["conditions"]:
            atom=tuple(condition)
            if atom in asked or atom in seen or len(result["research_tasks"])>=MAX_TASKS:continue
            seen.add(atom)
            refs=[e for e in o["evidence"] if any(e["evidence_id"]==s["evidence_id"] and condition in s["premises"] for s in o["lineage"])]
            if refs:result["research_tasks"].append(dict(kind="missing_premise",atom=condition,source_refs=refs,
                                                          authority="retrieval_only",status="unresolved"))
    if all(o["rendered_text"] for o in outcomes):
        result["rendered_text"]="\n".join(o["rendered_text"] for o in outcomes)
    return result


def run_prism_wisdom(app,message,*,context):
    """Standalone host-facing method delegates once to the authenticated SUN."""
    if not enabled():return _receipt("disabled",stop_reason="flag_off")
    from cpu_llm.semantic_understanding_node import run_semantic_understanding
    sun=run_semantic_understanding(app,message,context=context)
    return sun.get("prism_wisdom") or _receipt("incomplete",stop_reason=sun.get("status","no_receipt"))

"""Scoped bridge from semantic compiler receipts to existing deductive verifier."""
from collections import defaultdict, Counter
import os
from hashlib import sha256
from cpu_llm.access import source_allowed
from cpu_llm.source_ids import prefix_of,is_paragraph_id
from cpu_llm.semantic_atoms import negate
from cpu_llm.logical_compiler import SCHEMA,VAR,ACTOR,GROUP,MAX_ENTITIES,MAX_RULES,compile_prompt,source_compilation,instantiate
from cpu_llm.condition_binding import _receipt,_closure,_relevant,evaluate_bound_groups


def bind_compiled(rows,stored,question,scenario,*,release,scope=None,nlp=None,node_get=None,semantic_contract=None):
    """Use only the original authorized texts and exact persisted compiler
    receipts. Semantic alignments are advisory, never premises or identity.
    """
    request=compile_prompt(question,scenario,nlp)
    from cpu_llm.sun_deep_trace import relation_active,diagnostic,summary,trace_source_clauses
    trace=relation_active()
    if trace is not None:
        trace.emit("compiler_goal_attempt",question_sha256=trace.word(question)["word_sha256"],
            status=request.get("goal_status"),diagnostic=diagnostic(request.get("goal_diagnostic")),
            candidate_diagnostic=diagnostic(request.get("candidate_diagnostic")),
            goal=summary(request.get("goal")),candidate=summary(request.get("goal_candidate")))
        for c in [*request["assumptions"],*request["blocked"]]:
            trace.emit("compiler_scenario_clause",origin=c.get("origin","scenario"),span=[c.get("start"),c.get("end")],
                status=c.get("status","blocked"),diagnostic=diagnostic(c.get("diagnostic")),atom=summary(c.get("atom")))
        reference=request.get("reference_binding") or {}
        if reference.get("schema")=="sun-blueprint-reference-v1":
            trace.emit("blueprint_reference_binding",status=reference["status"],
                antecedent_spans=[[x["start"],x["end"]] for x in reference["antecedents"]],
                bindings=[dict(origin=x["origin"],role=x["role"],basis=x["basis"],
                    span=[x["span"]["start"],x["span"]["end"]]) for x in reference["reference_bindings"]],
                declarations=len(reference["declarations"]),reasoning_admission=False,index_write=False)
        trace_source_clauses(rows,stored,"compiler_input")
    # Scope diagnostic metadata too, not just eventual proof rules. Do not
    # disclose stale or unauthorized source counts before the proof gate.
    authorized={}
    for row in rows:
        doc=row.get("document_id")
        if doc and source_allowed(doc,scope):
            authorized.setdefault(doc,set()).add(sha256(str(row.get("chunk_text","")).encode()).hexdigest())
    stored=[g for g in stored if g.get("document_id") in authorized and source_allowed(g["document_id"],scope)]
    current=[g for g in stored if authorized[g["document_id"]]=={g.get("source_sha256")}]
    reasons=Counter()
    for graph in current:
        reasons.update((graph.get("logical_compilation") or {}).get("blocked_reasons",{}))
    diagnostics=dict(schema=SCHEMA,goal_status=request.get("goal_status"),
        compiled_assumptions=len(request["assumptions"]),blocked_clauses=request["blocked"],goal_candidate=request.get("goal_candidate"),
        goal_diagnostic=request.get("goal_diagnostic",{}),candidate_diagnostic=request.get("candidate_diagnostic",{}),
        scenario_rejection_counts=request.get("scenario_rejection_counts",{}),
        source_graphs=len(current),source_rules=0,source_blocked_clauses=0,index_write=False,
        stored_rule_candidates=sum(len((g.get("logical_compilation") or {}).get("rules",[])) for g in current),
        stored_blocked_clauses=sum((g.get("logical_compilation") or {}).get("blocked",0) for g in current),
        stored_source_rejection_counts=dict(reasons))
    modal_handoff=request.get("modal_candidate_handoff")
    if modal_handoff is not None:
        diagnostics["modal_candidate_handoff"]=modal_handoff
        if trace is not None:
            trace.emit("modal_candidate_handoff",status=modal_handoff["status"],
                       operator=modal_handoff["operator"],senses=modal_handoff["sense_candidates"],
                       reasoning_admission=False)
    if semantic_contract is not None:
        from cpu_llm.semantic_contract import compiler_handoff
        diagnostics["semantic_contract_handoff"]=compiler_handoff(semantic_contract,request,question,scenario,rows,scope)
    def receipt(status,**extra):
        if trace is not None and status not in {"unresolved_language","unresolved_source_language"}:
            trace.emit("compiler_admission_gate",status="blocked",reason=status,
                goal_compiled=request.get("goal") is not None,blocked_scenario=len(request["blocked"]),
                node_verification="not_invoked")
        return _receipt(status,logical_compiler=diagnostics,**extra)
    goal=request["goal"]
    assumed=request["assumptions"]
    if goal is None or request["blocked"]:
        if trace is not None:trace.emit("compiler_admission_gate",status="blocked",goal_compiled=goal is not None,
            blocked_scenario=len(request["blocked"]),reason="goal_uncompiled" if goal is None else "scenario_uncompiled",
            source_replay="not_invoked",node_verification="not_invoked")
        extra={"modal_search_targets":[modal_handoff["search_target"]]} if modal_handoff else {}
        return receipt("unresolved_language",goal=goal,assumptions=assumed,**extra)
    if not release:return receipt("no_foundation")
    if node_get is None:
        from cpu_llm.reasoning.registry import get
        node_get=get
    conditional=request.get("conditional_query")
    # Keep query hypotheses distinct from the user scenario and from B.
    if conditional is not None:
        diagnostics["conditional_query"]=conditional
        assumed=[*assumed,dict(conditional["condition"],origin="query_condition")]
    assumptions={r["atom"] for r in assumed}
    if any(negate(a) in assumptions for a in assumptions):
        return receipt("conflicting_assumptions",goal=goal,assumptions=assumed)
    texts={}
    for row in rows:
        doc=row.get("document_id")
        if not doc or not source_allowed(doc,scope):continue
        text=str(row.get("chunk_text",""))
        if doc in texts and texts[doc]!=text:return receipt("conflicting_source_versions")
        texts[doc]=text
    groups=defaultdict(list)
    incomplete=set()
    seen=set()
    entities={goal[0],*(a[0] for a in assumptions)}-{VAR,GROUP}
    if len(entities)>MAX_ENTITIES:return receipt("budget_exhausted")
    structural_groups={};composition_active=False
    if os.getenv("CPU_LLM_SUN_BLUEPRINT_COMPOSITION")=="1":
        from cpu_llm.semantic_blueprint_composition import enabled,admitted_groups
        if enabled():
            composition_active=True
            structural_groups=admitted_groups(texts,current,nlp)
            diagnostics["structural_groups_replayed"]=sum(doc==g[0]["anchor_id"] for doc,g in structural_groups.items())
            diagnostics["structural_members_replayed"]=len(structural_groups)
            if trace is not None:trace.emit("blueprint_source_group_replay",groups=diagnostics["structural_groups_replayed"],members=len(structural_groups),reasoning_admission=False)
    # Full authorized source graph receipts, not only a similarity-selected
    # list: opposite-polarity and intermediate rules must remain visible.
    for graph in stored:
        doc=graph.get("document_id")
        if doc not in texts or not source_allowed(doc,scope) or doc in seen:continue
        seen.add(doc)
        text=texts[doc]
        key=prefix_of(doc) if is_paragraph_id(doc) else doc
        if doc in structural_groups and graph.get("source_sha256")==sha256(text.encode()).hexdigest() and graph.get("structural_group")==structural_groups[doc][0]:
            group,rules=structural_groups[doc]
            if doc==group["anchor_id"]:
                diagnostics["source_rules"]+=len(rules)
                for rule in rules:
                    for grounded in instantiate(rule,entities):
                        grounded["source"]=dict(group["spans"][0],foundation_release=release,compiler=SCHEMA,structural_group=group)
                        grounded["marker"]=rule["marker"]
                        if grounded not in groups[key]:groups[key].append(grounded)
                        if sum(map(len,groups.values()))>MAX_RULES:return receipt("budget_exhausted",goal=goal)
            continue
        if graph.get("structural_group") and composition_active:
            # Partial or stale group cannot be salvaged as individual facts.
            incomplete.add(key);continue
        receipt_data=graph.get("logical_compilation")
        digest=sha256(text.encode()).hexdigest()
        if graph.get("source_sha256")!=digest or not receipt_data:
            incomplete.add(key);continue
        # Independently recompile the selected exact chunk, including all
        # sentence boundaries, to detect stale/tampered/omitted rules.
        replay=source_compilation(text,nlp)
        if replay!=receipt_data:
            incomplete.add(key);continue
        diagnostics["source_rules"]+=len(replay["rules"])
        diagnostics["source_blocked_clauses"]+=replay["blocked"]
        if replay["blocked"] or replay["budget_exhausted"]:
            incomplete.add(key)
        for record in replay["rules"]:
            start,end=record["start"],record["end"]
            if not (0<=start<end<=len(text)) or text[start:end]!=record["quote"]:
                incomplete.add(key);continue
            rule=record["rule"]
            for grounded in instantiate(rule,entities):
                grounded["source"]=dict(document_id=doc,quote=record["quote"],start=start,end=end,
                    source_sha256=digest,foundation_release=release,compiler=SCHEMA)
                grounded["marker"]=rule["marker"]
                if grounded not in groups[key]:groups[key].append(grounded)
                if sum(map(len,groups.values()))>MAX_RULES:return receipt("budget_exhausted",goal=goal)
    for doc in texts:
        if doc not in seen:incomplete.add(prefix_of(doc) if is_paragraph_id(doc) else doc)
    diagnostics["incomplete_source_scopes"]=sorted(incomplete)
    common=dict(goal=goal,assumptions=assumed,candidate_count=diagnostics["source_rules"],
                admitted_candidate_count=sum(map(len,groups.values())),rejected_candidate_count=0,logical_compiler=diagnostics)
    from cpu_llm.contextual_logic_binding import family_id,source_role_bindings,search_targets
    if family_id(goal):
        # Actual A/B executable handoff: a typed A family reference must
        # meet a scoped, fully replayed B rule with an explicit class guard.
        # Do not prune other source rules or weaken full-scope replay.
        role_matches=source_role_bindings(goal,assumed,groups)
        diagnostics["contextual_role_binding"]=dict(matches=role_matches,
            reference=request.get("reference_binding"),status="matched" if role_matches else "unresolved",
            reasoning_admission=False)
        common["contextual_search_targets"]=search_targets(goal,assumed)
        from cpu_llm.sun_deep_trace import event as trace_event
        trace_event("contextual_role_binding",status="matched" if role_matches else "unresolved",
                    matches=len(role_matches),targets=len(common["contextual_search_targets"]))
        if not role_matches and not incomplete:
            if trace is not None:trace.emit("compiler_admission_gate",status="blocked",reason="unresolved_contextual_role",
                goal_compiled=True,blocked_scenario=0,source_replay="completed",node_verification="not_invoked")
            return _receipt("unresolved_contextual_role",**common)
    if incomplete:
        if trace is not None:trace.emit("compiler_admission_gate",status="blocked",reason="incomplete_source_scope",
            goal_compiled=True,blocked_scenario=0,source_replay="completed",node_verification="not_invoked",
            incomplete_scopes=len(incomplete),source_rules=diagnostics["source_rules"])
        # Keep compiled candidate obligations visible, but do not claim a
        # whole retrieved-scope decision while language may hide a defeater.
        # This is deliberately stricter than the legacy ground experiment.
        obligations=[dict(head=r["head"],premises=r["premises"],source=r["source"])
                     for rules in groups.values() for r in _relevant(rules,goal)][:16]
        return receipt("unresolved_source_language",goal=goal,assumptions=assumed,candidate_obligations=obligations,**({"contextual_search_targets":common["contextual_search_targets"]} if "contextual_search_targets" in common else {}))
    if trace is not None:trace.emit("compiler_admission_gate",status="admitted_for_verification",
        goal_compiled=True,blocked_scenario=0,source_rules=diagnostics["source_rules"],grounded_rules=common["admitted_candidate_count"])
    direct=evaluate_bound_groups(groups,goal,assumed,node_get,common)
    if trace is not None:trace.emit("compiler_verification_result",status=direct.get("status"),proof_verified=direct.get("proof_verified",False))
    if conditional is not None:
        # Only the exact asked antecedent is tested; never add a guessed
        # condition or present this implication as an unconditional decision.
        if not direct.get("proof_verified"):return direct
        branch=dict(decision=direct["decision"],sufficient_conditions=[conditional["condition"]["atom"]],
                    proof=direct["proof"],evidence=direct["evidence"],source_results=direct["source_results"])
        return dict(schema="sfg-condition-binding-v1",status="verified_conditional",decision="conditional",
                    proof_verified=True,conditional_implication_only=True,
                    conditional_on_user_scenario=bool(request["assumptions"]),index_write=False,
                    scope="retrieved_subset",**common,branches=[branch],evidence=direct["evidence"])
    if direct["status"]!="unresolved":return direct
    # Conditional outcome is a verified sufficient condition, not a finding
    # that the condition holds or that it is necessary. Limit to explicit
    # source IF rules with unknown (not contradicted) antecedents.
    branches=[]
    for rules in groups.values():
        relevant=_relevant(rules,goal)
        known,_,exhausted=_closure(assumptions,relevant)
        if exhausted:continue
        for r in relevant:
            if r.get("marker")!="if" or r["head"] not in (goal,negate(goal)):continue
            missing=[p for p in r["premises"] if p not in known]
            if not missing or any(negate(p) in known for p in missing):continue
            hypothetical=assumed+[dict(atom=p,status="hypothetical_condition_not_asserted") for p in missing]
            checked=evaluate_bound_groups(groups,goal,hypothetical,node_get,dict(common,assumptions=hypothetical))
            if checked.get("proof_verified"):
                branch=dict(decision=checked["decision"],sufficient_conditions=missing,proof=checked["proof"],
                            evidence=checked["evidence"],source_results=checked["source_results"])
                if branch not in branches:branches.append(branch)
            if len(branches)>=4:break
        if len(branches)>=4:break
    if not branches:return direct
    evidence=[]
    for b in branches:
        for e in b["evidence"]:
            if e not in evidence:evidence.append(e)
    return dict(schema="sfg-condition-binding-v1",status="verified_conditional",decision="conditional",
        proof_verified=True,conditional_implication_only=True,conditional_on_user_scenario=bool(assumed),
        index_write=False,scope="retrieved_subset",**common,branches=branches,evidence=evidence)


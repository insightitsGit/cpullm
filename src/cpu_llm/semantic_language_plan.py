"""Bounded SUN language IR: exact spans, lexicon senses, and existing atoms.

The plan can nominate guarded searches and replay explicitly separable goals.
Never manufacture facts, resolve a modal by guessing, or promote a leaf answer.
"""
import re
from hashlib import sha256
from cpu_llm.access import source_allowed

SCHEMA="sun-language-plan-v1"
MAX_LEAVES=2
MAX_SOURCE_NOTES=16
_POLAR=re.compile(r"^(?:am|is|are|do|does|did|can|could|may|must|should|will|would|has|have)\b",re.I)
_SCOPE=re.compile(r"\b(?:unless|except|only|either|neither|or|but|although|because|while|when|not both)\b",re.I)
_MODAL=re.compile(r"\b(?:can|could|may|might|must|shall|should|will|would|need to|permitted|allowed|not|never)\b",re.I)
_POSSESSIVE=re.compile(r"\b(my|our)\s+(mother|father|brother|sister|parent|child|son|daughter|spouse|friend)\b",re.I)
_EVENT_REF=re.compile(r"\b(?:this|that)\b",re.I)


def _span(text,start,end):
    return dict(start=start,end=end,text=text[start:end])


def _lex(text,interpret):
    """Use actual dictionary masks even when rewrites are guarded."""
    d=interpret(text)
    masks=[]
    for m in d.get("phrase_masks",[])[:16]:
        a,b=m.get("start"),m.get("end")
        if type(a) is int and type(b) is int and 0<=a<b<=len(text) and text[a:b]==m.get("text"):
            masks.append(dict(id=m["id"],sense=m["sense"],**_span(text,a,b),reasoning_admission=False))
    return dict(version=d.get("version"),status=d.get("status"),phrase_masks=masks)


def build_language_plan(question,scenario,semantic,stored,rows,*,scope,nlp=None,interpret=None,compile_leaf=None):
    if interpret is None:
        from cpu_llm.query_dictionary import interpret_prompt,lexical_binding_enabled
        interpret=lambda text:interpret_prompt(text,extended=lexical_binding_enabled())
    if compile_leaf is None:
        from cpu_llm.logical_compiler import compile_atom
        compile_leaf=lambda text:compile_atom(text,nlp,question=True,request=True)
    lex=_lex(question,interpret)
    context=[]; references=[]; boundaries=[]; leaves=[]
    # Only an explicitly separated final interrogative is considered. Earlier
    # question text stays discourse context, never silently becomes a fact.
    start=0
    for m in re.finditer(r"[.!]\s+(?=(?:am|is|are|do|does|did|can|could|may|must|should|will|would|has|have)\b)",question,re.I):
        start=m.end()
    if start:
        context.append(_span(question,0,start))
    end=len(question)
    active=question[start:end]
    grammar="single"
    parts=[(start,end)]
    condition=None
    markers=list(re.finditer(r"\bif\b",active,re.I))
    if len(markers)==1 and not _SCOPE.search(active):
        a,b=start+markers[0].start(),start+markers[0].end()
        if a>start and question[a-1].isspace():
            grammar="conditional"
            boundaries.append(dict(kind="if",**_span(question,a,b)))
            condition=dict(**_span(question,b,end),status="hypothetical_not_asserted")
            parts=[(start,a)]
    elif markers or _SCOPE.search(active):
        grammar="unresolved_scope"
    else:
        joins=list(re.finditer(r"\band\b",active,re.I))
        if joins:
            grammar="conjunction_candidate"
            if len(joins)==1:
                a,b=start+joins[0].start(),start+joins[0].end()
                boundaries.append(dict(kind="and",**_span(question,a,b)))
                # Only independently complete interrogatives are executable.
                if _POLAR.match(question[start:a].strip()) and _POLAR.match(question[b:end].strip()):
                    grammar="explicit_conjunction"
                    parts=[(start,a),(b,end)]
                elif (any(start<=f.get("predicate_start",-1)<a for f in (semantic or {}).get("frames",[]) if f.get("origin")=="query_goal")
                      and any(b<=f.get("predicate_start",-1)<end for f in (semantic or {}).get("frames",[]) if f.get("origin")=="query_goal")):
                    # Shared-auxiliary coordination is segmented as candidates,
                    # without copying an unverified subject or modal.
                    parts=[(start,a),(b,end)]
    for a,b in parts[:MAX_LEAVES]:
        raw=question[a:b]
        text=raw.strip().rstrip("?").strip()+"?"
        executable=None
        if grammar in {"single","explicit_conjunction","conditional"} and not context:
            executable=compile_leaf(text)
        leaves.append(dict(**_span(question,a,b),question=text,atom=list(executable) if executable else None,
                           status="compiled_candidate" if executable else "unresolved",reasoning_admission=False))
    for m in _POSSESSIVE.finditer(question):
        references.append(dict(**_span(question,*m.span()),kind="explicit_possessive",
            relation=m[2].casefold()+"_of",anchor="request_speaker" if m[1].casefold()=="my" else "request_group",
            status="request_local_candidate",reasoning_admission=False))
    if context:
        for m in _EVENT_REF.finditer(question,start):
            references.append(dict(**_span(question,*m.span()),kind="discourse_event",
                antecedent_span=[0,start],status="unresolved_event_candidate",reasoning_admission=False))
    # Preserve parser-observed actions and exact roles, including particles,
    # modal markers and negation. No inferred subject for a conjunction.
    actions=[]
    for f in (semantic or {}).get("frames",[]):
        if f.get("origin")!="query_goal" or f.get("representation")!="dependency_candidate":continue
        a,b=f.get("predicate_start"),f.get("predicate_end")
        if type(a) is not int or type(b) is not int or not 0<=a<b<=len(question):continue
        roles=[]
        for r in f.get("roles",[]):
            x,y=r.get("start"),r.get("end")
            if type(x) is int and type(y) is int and 0<=x<y<=len(question) and question[x:y]==r.get("text"):
                roles.append(dict(role=r["role"],**_span(question,x,y)))
        actions.append(dict(**_span(question,a,b),lemma=f.get("predicate"),roles=roles,
            phrase_senses=[m["id"] for m in lex["phrase_masks"] if m["start"]<=a<m["end"]],
            modality="unresolved",reasoning_admission=False))
        if len(actions)>=16:break
    targets=[]
    # Phrase sense and decomposition guide retrieval, not proof.
    for m in lex["phrase_masks"]:
        query=f"{m['text']} {m['sense']} {active.strip()}"
        if len(query)<=500 and query not in [t["query"] for t in targets]:
            targets.append(dict(kind="language_sense",query=query,reasoning_admission=False))
    if grammar=="conditional" or (grammar in {"explicit_conjunction","conjunction_candidate"} and len(leaves)>1):
        for leaf in leaves:
            if leaf["question"]!=question and len(leaf["question"])<=500:
                targets.append(dict(kind="language_subgoal",query=leaf["question"],reasoning_admission=False))
    if condition is not None and len(condition["text"])<=500:
        targets.append(dict(kind="language_condition",query=condition["text"].strip(),reasoning_admission=False))
    # Reuse source chunks and existing dictionary; no reparse or stored rewrite.
    by_id={r["document_id"]:r["chunk_text"] for r in rows if source_allowed(r.get("document_id",""),scope)}
    notes=[]
    for source in stored:
        doc=source.get("document_id")
        text=by_id.get(doc)
        if not isinstance(text,str) or sha256(text.encode()).hexdigest()!=source.get("source_sha256"):continue
        masks=_lex(text,interpret)["phrase_masks"]
        if masks:
            notes.append(dict(document_id=doc,source_sha256=source["source_sha256"],phrase_masks=masks))
        if len(notes)>=MAX_SOURCE_NOTES:break
    replayable=grammar=="explicit_conjunction" and not context and len(leaves)==2 and all(l["atom"] for l in leaves)
    result=dict(schema=SCHEMA,status="interpreted_candidate",grammar=grammar,lexicon=lex,
        context=context,condition=condition,boundaries=boundaries,leaves=leaves,references=references,
        actions=actions,modal_markers=[_span(question,*m.span()) for m in _MODAL.finditer(question)],
        source_annotations=notes,search_targets=targets[:2],replayable=bool(replayable),
        reasoning_admission=False,promotion="blocked",index_write=False)

    # Same exact constructor as the proof compiler. The verifier independently
    # replays the original question, never trusts this advisory receipt.
    if grammar=="conditional":
        from cpu_llm.logical_compiler import compile_conditional_query
        conditional=compile_conditional_query(question,nlp)
        if conditional is not None:result["conditional_query"]=conditional
    from cpu_llm.logical_compiler import contextual_reference_enabled
    from cpu_llm.contextual_logic_binding import enabled as role_enabled
    if (contextual_reference_enabled() or role_enabled()) and re.match(r"^(?:is|are|does|do|can|may|must|should|could|might|will|would)\s+(?:this|that|my)\s+",question,re.I):
        from cpu_llm.logical_compiler import compile_prompt
        reference=compile_prompt(question,scenario,nlp).get("reference_binding")
        if reference is not None:result["reference_binding"]=reference
    from cpu_llm.query_dictionary import lexical_binding_enabled,frame_action_senses
    if lexical_binding_enabled():
        frames=(semantic or {}).get("frames",[])
        result["lexical_action_senses"]=frame_action_senses(question,[f for f in frames if f.get("origin")=="query_goal"])
        result["scenario_lexical_action_senses"]=frame_action_senses(scenario,[f for f in frames if f.get("origin")=="user_assumption"])
        result["source_lexical_sense_summary"]=[dict(document_id=g["document_id"],source_sha256=g["source_sha256"],senses=len(frame_action_senses(by_id[g["document_id"]],g.get("frames",[])))) for g in stored[:40] if g.get("document_id") in by_id and g.get("source_sha256")==sha256(by_id[g["document_id"]].encode()).hexdigest()]
    from cpu_llm.semantic_relation_grounding import enabled as grounding_enabled,build as ground
    if grounding_enabled():
        result["relation_grounding"]=ground(question,scenario,semantic,stored,rows,scope=scope)
    from cpu_llm.kb_lexicon import enabled as kb_lexicon_enabled,lookup as lookup_kb_lexicon
    if kb_lexicon_enabled():
        result["kb_lexicon"]=lookup_kb_lexicon(question,scenario,semantic,stored,rows,scope=scope)
    from cpu_llm.compositional_semantics import enabled,inspect_composition,node_plan
    if enabled():
        frames=(semantic or {}).get("frames",[])
        result["compositional_ir"]=inspect_composition(question,[f for f in frames if f.get("origin")=="query_goal"])
        result["scenario_ir"]=inspect_composition(scenario,[f for f in frames if f.get("origin")=="user_assumption"])
        result["source_ir_summary"]=[]
        for source in stored[:40]:
            doc=source.get("document_id");text=by_id.get(doc);ir=source.get("compositional_ir") or {}
            if isinstance(text,str) and source.get("source_sha256")==sha256(text.encode()).hexdigest()==ir.get("text_sha256"):
                result["source_ir_summary"].append(dict(document_id=doc,source_sha256=source["source_sha256"],
                    modals=len(ir.get("modals",[])),scopes=len(ir.get("scopes",[])),directions=len(ir.get("directions",[]))))
        result["node_plan"]=node_plan(result["compositional_ir"],result)
    return result


def replay_separable_goals(plan,rows,stored,scenario,*,release,scope,nlp,verify=None):
    """Only complete explicit conjuncts may independently replay the existing verifier."""
    if not plan.get("replayable"):
        return []
    if verify is None:
        from cpu_llm.logical_binding import bind_compiled
        verify=bind_compiled
    result=[]
    for leaf in plan["leaves"][:MAX_LEAVES]:
        check=verify(rows,stored,leaf["question"],scenario,release=release,scope=scope,nlp=nlp)
        # Keep a diagnostic, not a second answer or proof promoted to parent.
        result.append(dict(status=check.get("status"),proof_verified=bool(check.get("proof_verified")),
                           decision=check.get("decision"),promotion="blocked",reasoning_admission=False))
    return result

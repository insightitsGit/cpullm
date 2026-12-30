"""Versioned SUN A/B semantic handoff; observations are never proof premises.

Reuse the existing stored graph and language plan. No parser invocation, vector
write, model dependency, or source fetch. Each source span is independently
checked against the current authorized chunk. A and B identities never merge.
"""
import json
import os
import re
from collections import Counter
from hashlib import sha256
from cpu_llm.access import source_allowed
from cpu_llm.query_dictionary import frame_action_senses
from cpu_llm.reasoning.registry import available

SCHEMA="sun-semantic-contract-v1"
FLAG="CPU_LLM_STIR_CONTRACT"
MAX_SOURCES=40
MAX_FRAMES=192
MAX_TARGETS=3
_WORD=re.compile(r"[A-Za-z0-9][A-Za-z0-9 -]{0,119}")
_ACTOR_ROLES={"nsubj","nsubjpass","csubj","csubjpass"}
_OBJECT_ROLES={"dobj","obj","attr","acomp","oprd","dative"}
_MODAL={"can","could","may","might","must","shall","should","will","would"}


def enabled():
    return os.getenv(FLAG)=="1"


def _hash(text):
    return sha256(text.encode()).hexdigest()


def _digest(obj):
    return _hash(json.dumps(obj,sort_keys=True,ensure_ascii=False,separators=(",",":")))


def _span(text,r):
    a,b=r.get("start"),r.get("end")
    return type(a) is int and type(b) is int and 0<=a<b<=len(text) and text[a:b]==r.get("text")


def _norm(s):
    return " ".join(s.casefold().split())


def _checked_frame(text,f,origin):
    if f.get("origin")!=origin or not _span(text,f) or f.get("reasoning_admission") is not False:
        return None
    if f.get("representation") not in {"dependency_candidate","reviewed_atom"}:
        return None
    p=f.get("predicate")
    if not isinstance(p,str) or not p or len(p)>120:return None
    out={k:f[k] for k in ("start","end","text","predicate","representation","origin")}
    out.update(polarity=f.get("polarity","unresolved"),modality=f.get("modality","unresolved"),
               reasoning_admission=False)
    if f["representation"]=="reviewed_atom":
        # Retain exact reviewed atom as an observation; verifier recompiles it.
        out.update(subject=f.get("subject"),object=f.get("object"),
                   premises=f.get("premises",[]),exceptions=f.get("exceptions",[]))
        return out
    a,b=f.get("predicate_start"),f.get("predicate_end")
    if type(a) is not int or type(b) is not int or not f["start"]<=a<b<=f["end"]:return None
    if f.get("predicate_text",text[a:b])!=text[a:b]:return None
    out.update(predicate_start=a,predicate_end=b,predicate_text=text[a:b],
               predicate_dependency=f.get("predicate_dependency","unknown"),
               predicate_pos=f.get("predicate_pos","unknown"))
    roles=[]
    for role in f.get("roles",[]):
        if not isinstance(role.get("role"),str) or not _span(text,role) or not f["start"]<=role["start"]<role["end"]<=f["end"]:
            return None
        roles.append({k:role[k] for k in ("role","start","end","text")})
    qualifiers=[]
    for q in f.get("qualifiers",[]):
        if not _span(text,q) or not f["start"]<=q["start"]<q["end"]<=f["end"]:return None
        qualifiers.append({k:q[k] for k in ("start","end","text","dependency") if k in q})
    out.update(roles=roles,qualifiers=qualifiers)
    return out


def _frames(text,frames,origin):
    return [v for f in frames[:24] if (v:=_checked_frame(text,f,origin)) is not None]


def _qualified_audit(text,frames,records,doc):
    """Suppress false relation candidates in the contract, not legacy extraction.

    A predicate surface used as an adjectival modifier (e.g. reduced rate)
    cannot be a directed event. A fully matching subject and root/predicate
    span must exist before a lexical relation is a role-aligned candidate.
    Modal/qualified spans retain unresolved scope rather than becoming rules.
    """
    result=[]
    for r in records[:64]:
        if r.get("document_id")!=doc or r.get("source_sha256")!=_hash(text):continue
        a,b=r.get("start"),r.get("end")
        if type(a) is not int or type(b) is not int or not 0<=a<b<=len(text) or text[a:b]!=r.get("quote"):continue
        surface=r.get("predicate_surface","")
        subject=r.get("subject","")
        if not isinstance(surface,str) or not isinstance(subject,str) or not surface:continue
        exact=[];modifiers=[]
        for f in frames:
            if f["representation"]!="dependency_candidate" or not a<=f["predicate_start"]<f["predicate_end"]<=b:continue
            if _norm(f["predicate_text"])!=_norm(surface):continue
            if f["predicate_dependency"] in {"amod","acl","relcl"}:
                modifiers.append(f["predicate_start"])
            elif any(x["role"] in _ACTOR_ROLES and _norm(x["text"])==_norm(subject) for x in f["roles"]):
                exact.append(f["predicate_start"])
        if exact:status="role_aligned_candidate"
        elif modifiers or re.search(r"\b(?:a|an|the)$",subject,re.I):status="rejected_predicate_attachment"
        else:status="unresolved_role_or_scope"
        result.append(dict(document_id=doc,source_sha256=_hash(text),start=a,end=b,quote=text[a:b],
                           predicate=r.get("predicate"),predicate_surface=surface,subject=subject,
                           status=status,matching_predicate_offsets=exact,modifier_offsets=modifiers,
                           reasoning_admission=False))
    return result


def _references(question,scenario,language):
    refs=[]
    for r in language.get("references",[])[:16]:
        if not _span(question,r) or r.get("kind")!="explicit_possessive":continue
        matches=[dict(start=m.start(),end=m.end(),text=m.group()) for m in re.finditer(r"(?<!\w)"+re.escape(r["text"])+r"(?!\w)",scenario,re.I)]
        refs.append(dict(start=r["start"],end=r["end"],text=r["text"],relation=r.get("relation"),
                         anchor=r.get("anchor"),scenario_mentions=matches[:8],
                         status="explicit_mention_candidate" if len(matches)==1 else "unresolved_identity",
                         reasoning_admission=False))
    return refs


def _goal_targets(question,frames,senses):
    """Search the main action, not an embedded payment event or scenario role.

    Alternatives are retrieval-only. No B record chooses an A interpretation.
    """
    targets=[]
    roots=[f for f in frames if f["representation"]=="dependency_candidate" and f["predicate_dependency"]=="ROOT"]
    if len(roots)!=1:return []
    root=roots[0]
    objects=[r["text"] for r in root["roles"] if r["role"] in _OBJECT_ROLES and _WORD.fullmatch(r["text"])]
    particles=[r["text"] for r in root["roles"] if r["role"]=="prt" and _WORD.fullmatch(r["text"])]
    if not objects:return []
    # Include the subordinate event's explicit object/endpoint as context,
    # never as a role of the root action.
    context=[]
    for f in frames:
        if f is root or f["representation"]!="dependency_candidate":continue
        for r in f["roles"]:
            if r["role"].startswith("prep:") and _WORD.fullmatch(r["text"]) and r["text"] not in context:
                context.append(r["text"])
    actions=[]
    for s in senses:
        if s.get("predicate_span")!=[root["predicate_start"],root["predicate_end"]]:continue
        for option in s.get("senses",[]):
            for term in option.get("candidate_predicates",[]):
                term=term.replace("_"," ")
                if _WORD.fullmatch(term) and term not in actions:actions.append(term)
    if not actions:actions=[" ".join([root["predicate"],*particles])]
    for action in actions[:MAX_TARGETS]:
        query=" ".join([action,*objects,*context[:2]])
        if len(query)<=300 and query not in [r["query"] for r in targets]:
            targets.append(dict(kind="semantic_contract_goal",query=query,
                                goal_predicate_span=[root["predicate_start"],root["predicate_end"]],
                                status="retrieval_candidate",reasoning_admission=False))
    return targets


def build(question,scenario,semantic,stored,rows,*,scope,language=None,qualified=(),store=None):
    language=language or {}
    semantic=semantic or {}
    current={};conflicts=set()
    for r in rows[:MAX_SOURCES]:
        doc,t=r.get("document_id"),r.get("chunk_text")
        if not isinstance(doc,str) or not isinstance(t,str) or not source_allowed(doc,scope):continue
        if doc in current and current[doc]!=t:conflicts.add(doc)
        current[doc]=t
    qframes=_frames(question,[f for f in semantic.get("frames",[]) if f.get("origin")=="query_goal"],"query_goal")
    sframes=_frames(scenario,[f for f in semantic.get("frames",[]) if f.get("origin")=="user_assumption"],"user_assumption")
    # Same immutable root vocabulary as semantic_root_profile; no inferred facts.
    from cpu_llm.foundation_store import bundled_foundation
    from cpu_llm.semantic_root_profile import _pack
    store=store or bundled_foundation()
    root_pack,root_release=_pack()
    roots={}
    def decorate(frames):
        for f in frames:
            if f["representation"]!="dependency_candidate":continue
            lemma=f["predicate"]
            if lemma not in roots:
                roots[lemma]=sorted({p["id"] for p in store.predicate_types(lemma)} |
                    {p for p in root_pack["predicate_roots"].get(lemma,[]) if store.predicate(p)})
            f["root_candidates"]=roots[lemma]
            f["event_candidate"]="event:"+lemma
    decorate(qframes);decorate(sframes)
    senses=frame_action_senses(question,qframes)
    refs=_references(question,scenario,language)
    from cpu_llm.sun_source_structure import enabled as structure_enabled,observation,identity_observations
    structural=structure_enabled()
    structure_rows={k:v for k,v in current.items() if k not in conflicts} if structural else {}
    sources=[];seen=set();count=0
    for g in sorted(stored[:MAX_SOURCES],key=lambda x:str(x.get("document_id",""))):
        doc=g.get("document_id");text=current.get(doc)
        if text is None or doc in seen or doc in conflicts or g.get("source_sha256")!=_hash(text):continue
        seen.add(doc)
        fs=_frames(text,g.get("frames",[]),"source_candidate")[:max(0,MAX_FRAMES-count)]
        count+=len(fs)
        decorate(fs)
        sources.append(dict(document_id=doc,source_sha256=_hash(text),frames=fs,
                            qualified_audit=_qualified_audit(text,fs,qualified,doc),
                            reasoning_admission=False))
        if structural:
            sources[-1]["source_structure"]=observation(doc,text,structure_rows)
    goals=[dict(predicate=f["predicate"],span=[f["predicate_start"],f["predicate_end"]],
                roles=f["roles"],modality=f["modality"],reasoning_admission=False)
           for f in qframes if f["representation"]=="dependency_candidate" and f["predicate_dependency"]=="ROOT"]
    blockers=[]
    if not goals:blockers.append("no_unique_matrix_goal")
    if len(goals)>1:blockers.append("multiple_matrix_goals")
    if refs:blockers.append("request_reference_requires_validation")
    if any(s.get("senses") for s in senses):blockers.append("lexical_sense_requires_validation")
    if any(_norm(x["text"]) in _MODAL for f in qframes for x in f.get("qualifiers",[])):
        blockers.append("modal_scope_requires_validation")
    if not semantic.get("goal"):blockers.append("uncompiled_goal")
    nodes=(language.get("node_plan") or {}).get("registry",[])
    out=dict(schema=SCHEMA,foundation_release=store.release,root_release=root_release,question_sha256=_hash(question),scenario_sha256=_hash(scenario),
             group_a=dict(question_frames=qframes,scenario_frames=sframes,references=refs,action_senses=senses,goals=goals),
             group_b=sources,blockers=blockers,search_targets=_goal_targets(question,qframes,senses),
             registered_nodes=[n for n in nodes if n in available()],metrics=dict(question_frames=len(qframes),
                scenario_frames=len(sframes),sources=len(sources),source_frames=count,
                qualified_statuses=dict(Counter(a["status"] for s in sources for a in s["qualified_audit"]))),
             status="candidate_only",reasoning_admission=False,promotion="blocked",index_write=False)
    if structural:
        out["group_a"]["identity_observations"]=identity_observations(question,scenario)
        out["metrics"]["source_structure_kinds"]=dict(Counter(s["source_structure"]["kind"] for s in sources))
        out["metrics"]["named_witnesses"]=sum(x["kind"]=="named_possessive_witness" for x in out["group_a"]["identity_observations"])
    if os.getenv("CPU_LLM_SUN_BLUEPRINT")=="1":
        from cpu_llm.semantic_blueprint import enabled as blueprint_enabled,contract_projection
        if blueprint_enabled():
            out["semantic_blueprint"]=contract_projection(question,scenario,qframes,sframes,sources,current,store)
            bp=out["semantic_blueprint"]
            out["metrics"]["blueprint"]=dict(question=len(bp["question"]["occurrences"]),scenario=len(bp["scenario"]["occurrences"]),
                source_occurrences=sum(len(x["projection"]["occurrences"]) for x in bp["sources"]),alignments=len(bp["alignments"]),targets=len(bp["search_targets"]))
    out["contract_sha256"]=_digest(out)
    return out


def validate(contract,question,scenario,rows,scope):
    """Validate the concrete contract at consumer boundaries, not its truth."""
    try:
        return _validate(contract,question,scenario,rows,scope)
    except (KeyError,TypeError,AttributeError,ValueError):
        return False


def _validate(contract,question,scenario,rows,scope):
    if not isinstance(contract,dict) or contract.get("schema")!=SCHEMA or contract.get("reasoning_admission") is not False or contract.get("promotion")!="blocked" or contract.get("index_write") is not False:return False
    if contract.get("question_sha256")!=_hash(question) or contract.get("scenario_sha256")!=_hash(scenario):return False
    if contract.get("contract_sha256")!=_digest({k:v for k,v in contract.items() if k!="contract_sha256"}):return False
    from cpu_llm.sun_source_structure import enabled as structure_enabled,observation,identity_observations
    structural=structure_enabled()
    a=contract.get("group_a",{})
    if structural and a.get("identity_observations")!=identity_observations(question,scenario):return False
    if not structural and "identity_observations" in a:return False
    for text,key,origin in ((question,"question_frames","query_goal"),(scenario,"scenario_frames","user_assumption")):
        for f in a.get(key,[]):
            if _checked_frame(text,f,origin) is None:return False
    qframes=a.get("question_frames",[])
    goals=[dict(predicate=f["predicate"],span=[f["predicate_start"],f["predicate_end"]],
                roles=f["roles"],modality=f["modality"],reasoning_admission=False)
           for f in qframes if f["representation"]=="dependency_candidate" and f["predicate_dependency"]=="ROOT"]
    if a.get("goals")!=goals:return False
    if a.get("action_senses")!=frame_action_senses(question,qframes):return False
    if contract.get("search_targets")!=_goal_targets(question,qframes,a["action_senses"]):return False
    for r in a.get("references",[]):
        if not _span(question,r) or r.get("reasoning_admission") is not False:return False
        for mention in r.get("scenario_mentions",[]):
            if not _span(scenario,mention) or _norm(mention["text"])!=_norm(r["text"]):return False
    if len(contract.get("group_b",[]))>MAX_SOURCES or sum(len(s.get("frames",[])) for s in contract.get("group_b",[]))>MAX_FRAMES:return False
    current={}
    for r in rows:
        doc,t=r.get("document_id"),r.get("chunk_text")
        if not isinstance(doc,str) or not isinstance(t,str) or not source_allowed(doc,scope):continue
        if doc in current and current[doc]!=t:return False
        current[doc]=t
    structure_rows={r["document_id"]:r["chunk_text"] for r in rows[:MAX_SOURCES] if r.get("document_id") in current} if structural else {}
    for s in contract.get("group_b",[]):
        doc=s.get("document_id");text=current.get(doc)
        if text is None or s.get("source_sha256")!=_hash(text) or s.get("reasoning_admission") is not False:return False
        if structural and s.get("source_structure")!=observation(doc,text,structure_rows):return False
        if not structural and "source_structure" in s:return False
        for f in s.get("frames",[]):
            if _checked_frame(text,f,"source_candidate") is None:return False
        for r in s.get("qualified_audit",[]):
            if r.get("document_id")!=doc or r.get("source_sha256")!=_hash(text) or r.get("reasoning_admission") is not False or not _span(text,dict(start=r.get("start"),end=r.get("end"),text=r.get("quote"))):return False
    if os.getenv("CPU_LLM_SUN_BLUEPRINT")=="1":
        from cpu_llm.semantic_blueprint import enabled as blueprint_enabled,contract_projection
        if blueprint_enabled():
            from cpu_llm.foundation_store import bundled_foundation
            store=bundled_foundation()
            if store.release!=contract.get("foundation_release"):return False
            bp=contract_projection(question,scenario,qframes,a.get("scenario_frames",[]),contract["group_b"],current,store)
            if bp!=contract.get("semantic_blueprint"):return False
            if contract["metrics"].get("blueprint")!=dict(question=len(bp["question"]["occurrences"]),scenario=len(bp["scenario"]["occurrences"]),source_occurrences=sum(len(x["projection"]["occurrences"]) for x in bp["sources"]),alignments=len(bp["alignments"]),targets=len(bp["search_targets"])):return False
        elif "semantic_blueprint" in contract:return False
    elif "semantic_blueprint" in contract:return False
    if any(t.get("reasoning_admission") is not False for t in contract.get("search_targets",[])):return False
    return True


def compiler_handoff(contract,request,question,scenario,rows,scope):
    """Join verified replay status and candidate context; no candidate becomes an atom."""
    if not validate(contract,question,scenario,rows,scope):
        return dict(status="invalid_contract",reasoning_admission=False)
    reference=request.get("reference_binding") or {}
    local_reference=({"reference_binding":dict(status="request_local_binding",
        bindings=len(reference.get("reference_bindings",[])),reasoning_admission=False)}
        if reference.get("schema")=="sun-blueprint-reference-v1" else {})
    return dict(status="existing_compiler_replayed",contract_sha256=contract["contract_sha256"],**local_reference,
                observed_goals=len(contract["group_a"]["goals"]),observed_references=len(contract["group_a"]["references"]),
                observed_scenario_frames=contract["metrics"]["scenario_frames"],
                compiled_goal=request.get("goal") is not None,compiled_assumptions=len(request.get("assumptions",[])),
                unresolved_clauses=len(request.get("blocked",[])),blockers=contract["blockers"],
                search_targets=contract["search_targets"],reasoning_admission=False,
                **({"blueprint":dict(contract["metrics"]["blueprint"],status="validated_candidate_context",reasoning_admission=False)} if "semantic_blueprint" in contract else {}))

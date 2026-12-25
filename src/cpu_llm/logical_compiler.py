"""Proof-oriented projection of the shared semantic graph.

Open predicate vocabulary uses the existing dependency parser. Full token
coverage, exact roles, tense, scope and explicit quantification are required;
embedding proximity never asserts identity. No model is downloaded here.
"""
import re
import os
import json
from collections import Counter
from hashlib import sha256
from cpu_llm.semantic_atoms import entity, parse_atom, parse_goal, negate, VERBS, norm

SCHEMA="semantic-logical-compiler-v1.1"
ACTOR="@request:individual"
GROUP="@request:group"
VAR="@bound:individual"
VAR_SURFACE="the semantic bound individual"
_INDIVIDUAL_SURFACE="the semantic request individual"
_GROUP_SURFACE="the semantic request group"
_RESERVED=re.compile(r"\bsemantic (?:bound|request) (?:individual|group)\b|@",re.I)
_SCOPE=re.compile(r"\b(?:or|either|neither|although|because|while|when|where|before|after|until|except|unless|if|only|usually|sometimes|normally|allegedly|reportedly|probably|possibly|said|says|claimed|claims|believes|believed)\b",re.I)
MAX_CLAUSES=32
MAX_RULES=64
MAX_ENTITIES=24


def relation_compiler_enabled():
    # Ingestion and independent replay must share this flag; execution remains
    # SUN shadow-only at the caller. Default off for the original engine.
    return os.getenv("CPU_LLM_SUN_RELATION_COMPILER")=="1" and os.getenv("CPU_LLM_LOGICAL_COMPILER")=="1"


def _identity(surface, *, request=False, variable=False):
    """Literal name or explicitly local pronoun; never similarity resolution."""
    s=norm(surface)
    if variable and s==VAR_SURFACE:
        return VAR
    if request and s in {"i","me",_INDIVIDUAL_SURFACE}:
        return ACTOR
    if request and s in {"we","us",_GROUP_SURFACE}:
        return GROUP
    if _RESERVED.search(s):
        return None
    return entity(s) if s.startswith("the ") else None


def _substitute_subject(text, request, question):
    if not request:
        return text
    # Change only a syntactically explicit first-person subject. No third-
    # person resolution or conversion of a possessive into entity identity.
    if question:
        return re.sub(r"^(Am|Are|Is|Do|Does|Did|May|Can|Must|Should) (I|we)\b",
                      lambda m:("Is" if m[1].casefold() in {"am","are"} else m[1])+" "+(_INDIVIDUAL_SURFACE if m[2].casefold()=="i" else _GROUP_SURFACE),text,flags=re.I)
    return re.sub(r"^(I|we)\b(?: (am|are)\b)?",lambda m:(_INDIVIDUAL_SURFACE if m[1].casefold()=="i" else _GROUP_SURFACE)+(" is" if m[2] else ""),text,flags=re.I)


def _specialize(atom, request, variable):
    if atom is None:
        return None
    out=list(atom)
    for idx in (0,2):
        s=out[idx]
        if s=="semantic bound individual":
            if not variable or idx!=0: return None
            out[idx]=VAR
        elif s in {"semantic request individual","semantic request group"}:
            if not request or idx!=0: return None
            out[idx]=ACTOR if s.endswith("individual") else GROUP
    return tuple(out)


def _fail(detail,reason,**fields):
    if detail is not None:
        detail.update(reason=reason,**fields)
    return None


def _np(token, *, request, variable, detail=None, action_target=False, target_depth=0):
    children=list(token.subtree)
    if token.pos_=="PRON":
        if len(children)!=1:return _fail(detail,"pronoun_has_dependents")
        name=_identity(token.text,request=request,variable=variable)
        return (name,{token.i}) if name else _fail(detail,"unresolved_reference")
    if token.pos_ not in {"NOUN","PROPN"}:
        return _fail(detail,"argument_not_nominal",pos=token.pos_)
    attachment=None
    if relation_compiler_enabled() and action_target and target_depth==0:
        preps=[t for t in token.children if t.dep_=="prep"]
        if len(preps)==1 and norm(preps[0].text) in {"of","for","on","in","with","to","at"}:
            prep=preps[0];objects=[t for t in prep.children if t.dep_=="pobj"]
            if len(objects)==1 and len(list(prep.children))==1:
                endpoint=_np(objects[0],request=request,variable=variable,detail={},action_target=True,target_depth=1)
                if endpoint is not None:
                    part_ids={t.i for t in prep.subtree}
                    if part_ids==endpoint[1]|{prep.i}:
                        children=[t for t in children if t.i not in part_ids]
                        attachment=(norm(prep.text),endpoint[0],part_ids)
    def attached(name,ids):
        if attachment is None:return name,ids
        role,endpoint,extra=attachment
        all_ids=ids|extra
        if max(all_ids)-min(all_ids)+1!=len(all_ids):return _fail(detail,"noncontiguous_target_attachment")
        return "@target-role:v1:"+json.dumps(dict(target=name,**{role:endpoint}),sort_keys=True,separators=(",",":")),all_ids
    unsupported=[t for t in children if t!=token and (t.dep_ not in {"det","compound","amod","nummod","flat","name"} or t.pos_ not in {"DET","NOUN","PROPN","ADJ","NUM"})]
    if unsupported:
        return _fail(detail,"noun_phrase_unsupported_dependents",dependencies=sorted({t.dep_+":"+t.pos_ for t in unsupported}))
    ids={t.i for t in children}
    if max(ids)-min(ids)+1!=len(ids):return _fail(detail,"noncontiguous_noun_phrase")
    phrase=" ".join(t.text for t in sorted(children,key=lambda t:t.i))
    definite=norm(phrase).startswith("the ")
    if not definite and not all(t.pos_=="PROPN" for t in children):
        # Only an action target under an explicit modal operator can denote
        # a class description instead of an individual. Preserve indefinite
        # vs bare wording; never instantiate a witness or equate the two.
        if relation_compiler_enabled() and action_target and token.pos_=="NOUN":
            ordered=sorted(children,key=lambda t:t.i)
            determiners=[t for t in ordered if t.dep_=="det"]
            kind="indefinite" if len(determiners)==1 and norm(determiners[0].text) in {"a","an"} and ordered[0]==determiners[0] else "bare" if not determiners else None
            if kind is not None and (kind!="indefinite" or token.tag_ in {"NN",""}):
                values=[t for t in ordered if t not in determiners]
                label=entity(" ".join(t.text for t in values),noun_lexemes={norm(t.text) for t in values if t.pos_ in {"NOUN","PROPN"}})
                if label:
                    if detail is not None:detail.update(reason="compiled_modal_class_target",target_kind=kind)
                    return attached("@target:v1:"+kind+":"+label,ids)
        return _fail(detail,"unbound_generic_or_existential")
    # Role-checked nominal tokens may share a spelling with a predicate.
    # This never relaxes the legacy string grammar, pronouns or scope words.
    nouns={norm(t.text) for t in children if t.pos_ in {"NOUN","PROPN"}}
    if definite:
        name=_identity(phrase,request=request,variable=variable)
        if name is None and not _RESERVED.search(phrase):
            name=entity(phrase,noun_lexemes=nouns)
    else:
        literal=entity(phrase,noun_lexemes=nouns)
        name="@name:"+literal if literal else None
    if name is None:return _fail(detail,"noun_identity_rejected")
    if detail is not None and not _RESERVED.search(phrase) and entity(phrase) is None:
        detail["nominal_predicate_collision_recovered"]=True
    return attached(name,ids)


def _modal_copula(sent,root,*,request,variable,detail):
    """Compile one explicit adjective state in a synthetic modal wrapper."""
    children=list(root.children)
    subjects=[t for t in children if t.dep_=="nsubj"]
    aux=[t for t in children if t.dep_=="aux"]
    complement=[t for t in children if t.dep_=="acomp" and t.pos_=="ADJ"]
    if (root.tag_!="VB" or len(subjects)!=1 or len(aux)!=1 or norm(aux[0].text)!="must"
            or len(complement)!=1 or len(list(complement[0].subtree))!=1):
        return _fail(detail,"modal_copula_scope_unresolved")
    subject_detail={}
    subject=_np(subjects[0],request=request,variable=variable,detail=subject_detail)
    if subject is None:return _fail(detail,"subject:"+subject_detail.get("reason","unknown"),argument=subject_detail)
    state=entity(complement[0].text)
    if not state:return _fail(detail,"modal_copula_state_unresolved")
    used={root.i,aux[0].i,complement[0].i}|subject[1]
    if any(t.i not in used and not (t.i==sent.end-1 and t.text==".") for t in sent):
        return _fail(detail,"modal_copula_uncovered_roles")
    if detail is not None:detail.update(reason="compiled_modal_copula",state=state)
    return (subject[0],"has_state",state,False,"asserted")


def _event(text,nlp,*,question=False,request=False,variable=False,action=False,candidate=False,detail=None,modal_roles=False,_bound_recipient_span=None):
    """Compile a complete single dependency tree (including explicit passive).

    action=True parses a synthetic 'the actor must VERB ...' wrapper solely
    to recover the role-complete action. The wrapper supplies no modality fact.
    """
    if nlp is None:return _fail(detail,"dependency_parser_unavailable")
    if len(text)>500:return _fail(detail,"clause_budget")
    if _SCOPE.search(text):return _fail(detail,"scope_or_coordination_marker")
    doc=nlp(text)
    from cpu_llm.sun_deep_trace import active,digest
    trace=active()
    if trace is not None:
        trace.emit("dependency_parse",input_sha256=digest(text),tokens=[dict(**trace.word(t.text.casefold()),index=t.i,dependency=t.dep_,pos=t.pos_,head=getattr(getattr(t,"head",None),"i",None)) for t in list(doc)[:128]])
    sentences=list(doc.sents)
    if len(sentences)!=1:return _fail(detail,"multiple_sentences")
    sent=sentences[0]; root=sent.root
    from cpu_llm.modal_binding import enabled as modal_binding_enabled, ambiguous_question
    expanded_candidate=bool(candidate and question and modal_binding_enabled() and ambiguous_question(text))
    # Explicit modal copula: keep the state and the outer operator separate.
    # No passive, implicit agent, or unconsumed modifier is accepted.
    if action and modal_binding_enabled() and root.pos_ in {"AUX","VERB"} and norm(root.lemma_)=="be":
        return _modal_copula(sent,root,request=request,variable=variable,detail=detail)
    if root.pos_!="VERB" or not re.fullmatch(r"[a-z][a-z-]*",root.lemma_.casefold()):return _fail(detail,"root_not_supported_verb",root_pos=root.pos_,root_tag=root.tag_)
    children=list(root.children)
    subjects=[t for t in children if t.dep_ in {"nsubj","nsubjpass"}]
    if len(subjects)!=1:return _fail(detail,"subject_cardinality",count=len(subjects))
    subject_detail={}
    subject=_np(subjects[0],request=request,variable=variable,detail=subject_detail)
    if subject is None:return _fail(detail,"subject:"+subject_detail.get("reason","unknown"),argument=subject_detail)
    if detail is not None and subject_detail.get("nominal_predicate_collision_recovered"):
        detail["subject_nominal_collision_recovered"]=True
    lemma=root.lemma_.casefold()
    used={root.i}|subject[1]
    sub=subject[0]; obj="@intransitive"
    auxiliaries=[t for t in children if t.dep_ in {"aux","auxpass"}]
    negatives=[t for t in children if t.dep_=="neg"]
    if len(negatives)>1 or any(norm(t.text) not in {"not","n't"} for t in negatives):return _fail(detail,"negation_scope")
    used.update(t.i for t in auxiliaries+negatives)
    modality="asserted"
    passive=subjects[0].dep_=="nsubjpass"
    direct=[t for t in children if t.dep_ in {"dobj","obj"}]
    if passive:
        # Past eventive passive only, with an explicit agent, no aspect loss.
        if len(auxiliaries)!=1 or norm(auxiliaries[0].text) not in {"was","were"} or root.tag_!="VBN" or direct:return _fail(detail,"passive_aspect_or_auxiliary")
        agents=[t for t in children if t.dep_=="agent" and norm(t.text)=="by"]
        if len(agents)!=1:return _fail(detail,"passive_agent_missing_or_ambiguous")
        agent=[t for t in agents[0].children if t.dep_=="pobj"]
        if len(agent)!=1:return _fail(detail,"passive_agent_cardinality")
        agent_detail={}
        actor=_np(agent[0],request=request,variable=variable,detail=agent_detail)
        if actor is None:return _fail(detail,"agent:"+agent_detail.get("reason","unknown"),argument=agent_detail)
        sub,obj=actor[0],sub
        used|=actor[1]|{agents[0].i}
        tense="past"
    else:
        if len(direct)>1:return _fail(detail,"object_cardinality")
        if direct:
            target_detail={}
            target=_np(direct[0],request=request,variable=variable,detail=target_detail,action_target=bool((action or expanded_candidate) and modal_roles))
            if target is None:return _fail(detail,"object:"+target_detail.get("reason","unknown"),argument=target_detail)
            if detail is not None and target_detail.get("nominal_predicate_collision_recovered"):
                detail["object_nominal_collision_recovered"]=True
            obj=target[0];used|=target[1]
        from cpu_llm.query_dictionary import lexical_binding_enabled,resolve_particle_action
        particles=sorted((t for t in children if t.dep_=="prt"),key=lambda t:t.i)
        if particles and lexical_binding_enabled():
            mapped=resolve_particle_action(lemma,[t.text.casefold() for t in particles],direct[0].lemma_.casefold() if len(direct)==1 else None)
            if mapped is None:
                # An ambiguous modal may carry a literal, observed dictionary
                # phrase as a search candidate, never an executable synonym.
                if not expanded_candidate:return _fail(detail,"lexical_particle_sense_unresolved")
                from cpu_llm.query_dictionary import action_senses, interpret_prompt
                choices=action_senses(lemma,[t.text.casefold() for t in particles])
                masks=interpret_prompt(text,extended=True)["phrase_masks"]
                phrase=" ".join([lemma,*[norm(t.text) for t in particles]])
                exact_mask=any(m["start"]==getattr(root,"idx",-1)
                               and m["end"]>=getattr(particles[-1],"idx",len(text))+len(particles[-1].text)
                               and (norm(m["text"])==phrase or norm(m["text"]).startswith(phrase+" "))
                               for m in masks)
                if not (choices or exact_mask):
                    return _fail(detail,"lexical_particle_sense_unresolved")
                lemma="-".join([lemma,*[norm(t.text) for t in particles]])
                if detail is not None:detail["literal_particle_candidate"]=lemma
            else:
                lemma=mapped
                if detail is not None:detail["reviewed_lexical_mapping"]=mapped
            used.update(t.i for t in particles)
        if modal_roles:
            # Exact directional role bundle; no dropping adjuncts or treating
            # a textual destination as a spatial-region proposition.
            preps=[t for t in children if t.dep_=="prep"]
            endpoints={}
            datives=[t for t in children if t.dep_=="dative"]
            if datives and os.getenv("CPU_LLM_SUN_BLUEPRINT_REFERENCES")=="1":
                from cpu_llm.semantic_blueprint_references import dative_enabled
                if dative_enabled():
                    if not action or len(datives)!=1 or not direct or lemma not in {"send","give","lend","show","offer"}:
                        return _fail(detail,"dative_role_unsupported")
                    recipient_detail={}
                    # A validated A-only discourse receipt can authorize one
                    # exact original dative token, not a rewritten noun phrase.
                    if _bound_recipient_span is not None:
                        token=datives[0]
                        if (not request or variable or token.pos_!="PRON" or
                            len(list(token.subtree))!=1 or token.text.casefold() not in {"her","him"} or
                            (token.idx,token.idx+len(token.text))!=_bound_recipient_span):
                            return _fail(detail,"dative_reference_span_mismatch")
                        recipient=("contextual referent",{token.i})
                    else:
                        recipient=_np(datives[0],request=request,variable=variable,detail=recipient_detail)
                    if recipient is None:return _fail(detail,"dative_recipient_unbound",argument=recipient_detail)
                    endpoints["recipient"]=recipient[0];used|=recipient[1]
            if _bound_recipient_span is not None and "recipient" not in endpoints:return _fail(detail,"dative_reference_not_consumed")
            if preps or endpoints:
                for prep in preps:
                    role=norm(prep.text)
                    permitted={"from","to","into"}
                    if relation_compiler_enabled():permitted|={"for","on","with","in","at","of"}
                    if role not in permitted or role in endpoints:
                        return _fail(detail,"modal_direction_role_unsupported",role=role)
                    targets=[t for t in prep.children if t.dep_=="pobj"]
                    if len(targets)!=1:return _fail(detail,"modal_direction_endpoint_cardinality",role=role)
                    endpoint_detail={}
                    endpoint=_np(targets[0],request=request,variable=variable,detail=endpoint_detail,action_target=bool((action or expanded_candidate) and relation_compiler_enabled()))
                    if endpoint is None:return _fail(detail,"modal_direction_endpoint_unbound",role=role,argument=endpoint_detail)
                    endpoints[role]=endpoint[0];used|=endpoint[1]|{prep.i}
                if relation_compiler_enabled():
                    # A directional source still requires its explicit
                    # destination. Non-directional arguments retain exact
                    # role labels and never imply spatial overlap.
                    if "from" in endpoints and not ({"to","into"} & endpoints.keys()):
                        return _fail(detail,"modal_direction_pair_incomplete")
                    if "to" in endpoints and "into" in endpoints:
                        return _fail(detail,"modal_direction_pair_ambiguous")
                    if "recipient" in endpoints and "to" in endpoints and endpoints["to"]==endpoints["recipient"]:
                        return _fail(detail,"duplicate_recipient_role")
                elif not direct or set(endpoints) not in ({"from","to"},{"from","into"}):
                    return _fail(detail,"modal_direction_pair_incomplete")
                obj="@roles:v1:"+json.dumps(dict(object=obj,**endpoints),sort_keys=True,separators=(",",":"))
        if action:
            if len(auxiliaries)!=1 or norm(auxiliaries[0].text)!="must" or root.tag_!="VB" or negatives:return _fail(detail,"action_scope")
            tense="action"
        elif auxiliaries:
            if len(auxiliaries)!=1 or root.tag_!="VB":return _fail(detail,"auxiliary_aspect_scope",aux_count=len(auxiliaries),root_tag=root.tag_)
            aux=norm(auxiliaries[0].text)
            if aux in {"do","does","did"}:
                if not question and not negatives:return _fail(detail,"unsupported_emphatic_auxiliary")
                tense="past" if aux=="did" else "present"
            elif candidate and aux in {"can","could","may","might","must","shall","should","will","would"}:
                tense="action";modality="unresolved:"+aux
            else:
                return _fail(detail,"unresolved_modal_or_aspect",auxiliary=aux)  # no scope loss
        else:
            if question or root.tag_ not in {"VBD","VBZ","VBP"}:return _fail(detail,"unsupported_finite_form",root_tag=root.tag_)
            tense="past" if root.tag_=="VBD" else "present"
    # All lexical tokens must have a role; modifiers, adjuncts, particle verbs,
    # embedded clauses and coordination are held, not flattened.
    final="?" if question else "."
    uncovered=[t.dep_+":"+t.pos_ for t in sent if t.i not in used and not (t.i==sent.end-1 and t.text==final)]
    if uncovered:return _fail(detail,"uncovered_dependency_roles",dependencies=sorted(set(uncovered)))
    if question and (not auxiliaries or auxiliaries[0].i>=subjects[0].i or negatives):
        return _fail(detail,"polar_question_scope")
    if detail is not None:detail.update(reason="compiled_event",modality=modality)
    return (sub,"event:"+lemma+":"+tense,obj,bool(negatives),modality)


def _permission(text,nlp,*,request,variable,question):
    # Explicit, unambiguous permission only. 'Can'/'may' remain ambiguous.
    if question:
        m=re.fullmatch(r"(?:Is|Are|Am) (.+?) (?:permitted|allowed) to (.+)\?",text,re.I)
        negative=False
    else:
        m=re.fullmatch(r"(.+?) (?:is|are|am) (?:(not) )?(?:permitted|allowed) to (.+)",text,re.I)
        negative=bool(m and m[2])
    if not m:return None
    subject=_identity(m[1],request=request,variable=variable)
    action_text=m[2] if question else m[3]
    if subject is None or _SCOPE.search(action_text):return None
    from cpu_llm.modal_binding import enabled as modal_binding_enabled
    if modal_binding_enabled() and nlp is not None:
        # Explicit permission may use the existing role-complete action
        # compiler; a rejected dependency tree is never rescued by a
        # weaker string grammar. Ambiguous bare CAN/MAY cannot enter here.
        event=_event(m[1]+" must "+action_text+".",nlp,action=True,
                     request=request,variable=variable,modal_roles=True)
        if event is None or event[0]!=subject:return None
        return (subject,event[1],event[2],negative,"permission")
    if nlp is not None:
        event=_event("The semantic action actor must "+action_text+".",nlp,action=True)
        if event is not None:
            return (subject,event[1],event[2],negative,"permission")
    # CPU-only exact controlled-action fallback; no unknown lexical guesses.
    p=parse_atom("The semantic action actor must "+action_text)
    if p and p["modality"]=="must":
        return (subject,"event:"+VERBS[p["predicate"]][0].replace(" ","-")+":action",p["atom"][2],negative,"permission")
    return None


def _compile_local_dative(text,nlp,span):
    """Replay a controlled original A recipient with its exact span.

    Only the validated discourse constructor invokes this; source compilation
    and the ordinary compiler have no bound-pronoun input.
    """
    from cpu_llm.semantic_blueprint_references import enabled as references_enabled
    from cpu_llm.compositional_semantics import enabled,parse_modal_surface,atom_mode
    if not references_enabled() or not enabled() or nlp is None or _SCOPE.search(text) or _RESERVED.search(text):return None
    modal=parse_modal_surface(text)
    if not modal or modal["subject"].casefold()!="i":return None
    start,end=span
    a,b=modal["action_span"]
    if not a<=start<end<=b or text[start:end].casefold() not in {"her","him"}:return None
    prefix=modal["subject"]+" must "
    translated=(len(prefix)+start-a,len(prefix)+end-a)
    event=_event(prefix+modal["action"]+".",nlp,action=True,request=True,
                 modal_roles=True,_bound_recipient_span=translated)
    if event is None:return None
    mode,negative=atom_mode(modal["operators"])
    return (*event[:3],negative,mode)


def compile_atom(text,nlp=None,*,question=False,request=False,variable=False,detail=None):
    from cpu_llm.semantic_query_graph import expand
    text=expand(text.strip())
    if not text or len(text)>500:return _fail(detail,"empty_or_clause_budget")
    if _SCOPE.search(text):return _fail(detail,"scope_or_coordination_marker")
    if not variable and _RESERVED.search(text):return _fail(detail,"reserved_internal_identifier")
    if question and not text.endswith("?"):return _fail(detail,"not_polar_question")
    if not question and text.endswith("."):text=text[:-1].strip()
    from cpu_llm.compositional_semantics import enabled,parse_modal_surface,atom_mode
    if enabled():
        modal=parse_modal_surface(text,question=question)
        if modal:
            action=modal["action"]
            action_detail={}
            if nlp is not None:
                # Preserve the actual subject surface and parse its nominal
                # role together with the complete action. The explicit must
                # wrapper is grammatical scaffolding, never a premise.
                event=_event(modal["subject"]+" must "+action+".",nlp,
                             action=True,request=request,variable=variable,
                             modal_roles=True,detail=action_detail)
                if event is not None:
                    subject=event[0]
            else:
                subject=_identity(modal["subject"],request=request,variable=variable)
                event=None
                if subject is not None:
                    parsed=parse_atom("The semantic action actor must "+action)
                    if parsed and parsed["modality"]=="must" and not parsed["atom"][3]:
                        event=(subject,"event:"+VERBS[parsed["predicate"]][0].replace(" ","-")+":action",parsed["atom"][2],False,"asserted")
                    else:action_detail["reason"]="controlled_action_unbound"
                else:action_detail["reason"]="subject:unresolved_reference"
            if event is not None:
                mode,negative=atom_mode(modal["operators"])
                if detail is not None:
                    detail.update(reason="compiled_compositional_modal",operators=modal["operators"])
                    from cpu_llm.modal_binding import enabled as modal_binding_enabled
                    if modal_binding_enabled():detail["action_diagnostic"]=action_detail
                return (subject,event[1],event[2],negative,mode)
            return _fail(detail,"compositional_modal_unbound_action",operators=modal["operators"],argument=action_detail)
        # A fully covered future event is not a legal obligation. Reuse the
        # exact dependency compiler's existing candidate path.
        if question and re.match(r"^will\b",text,re.I) and nlp is not None:
            event=_event(text,nlp,question=True,request=request,variable=variable,candidate=True)
            if event and event[4]=="unresolved:will":
                if detail is not None:detail.update(reason="compiled_future_event",operators=["future"])
                return (*event[:4],"compositional:v1:future")
    permission=_permission(text,nlp,request=request,variable=variable,question=question)
    if permission:
        if detail is not None:detail["reason"]="compiled_explicit_permission"
        return permission
    from cpu_llm.modal_binding import enabled as modal_binding_enabled
    if modal_binding_enabled() and re.search(r"\b(?:permitted|allowed) to\b",text,re.I):
        # The controlled copula parser can otherwise treat "the applicant
        # permitted to pay" as a noun when an explicit permission parse
        # failed. Do not reinterpret a rejected modal as asserted is_a.
        return _fail(detail,"explicit_permission_unbound_action")
    # The reviewed parser handles state/type/known relations. Preserve its
    # existing semantics, introducing only explicit request-local identity.
    canonical=_substitute_subject(text,request,question)
    if question:
        a=parse_goal(canonical)
    else:
        parsed=parse_atom(canonical)
        a=parsed["atom"] if parsed else None
    if a and a[4]=="asserted":
        specialized=_specialize(a,request,variable)
        if specialized is not None:
            if detail is not None:detail["reason"]="compiled_reviewed_atom"
            return specialized
        return _fail(detail,"unbound_internal_argument")
    if os.getenv("CPU_LLM_SUN_BLUEPRINT")=="1":
        from cpu_llm.semantic_blueprint import enabled as blueprint_enabled,residence_atom
        if blueprint_enabled():
            atom=residence_atom(text,question=question,request=request,variable=variable,identity=_identity,detail=detail)
            if atom is not None:return atom
    # First-person subjects are resolved on the original dependency tree,
    # not by injecting a globally named entity into the persistent graph.
    return _event(text if question else text+".",nlp,question=question,request=request,variable=variable,detail=detail)


def _sentences(text,nlp):
    # Preserve exact provenance; sentence parsing is used only for boundaries.
    if nlp is not None:
        spans=[(s.start_char,s.end_char,s.text) for s in nlp(text).sents if s.text.strip()]
        if relation_compiler_enabled():
            spans=[(a+len(q)-len(q.lstrip()), b-len(q)+len(q.rstrip()), q.strip()) for a,b,q in spans]
        return spans
    return [(m.start()+len(m.group())-len(m.group().lstrip()),m.end()-len(m.group())+len(m.group().rstrip()),m.group().strip())
            for m in re.finditer(r"[^\n.!?]+(?:[.!?]+|$|(?=\n))",text) if m.group().strip()]


def structured_query_enabled():
    # Shadow provider only; ordinary or legacy compiler contracts stay intact.
    return (os.getenv("CPU_LLM_STRUCTURED_QUERY")=="1"
            and os.getenv("CPU_LLM_SEMANTIC_NODE")=="1"
            and os.getenv("CPU_LLM_LOGICAL_COMPILER")=="1")


def compile_conditional_query(question,nlp=None):
    """One explicit IF, independent polar goal and asserted-form antecedent.

    The antecedent is a hypothetical local premise, not an asserted fact.
    Exact component coverage is replayed by the existing atom compiler.
    """
    if not structured_query_enabled() or not isinstance(question,str) or len(question)>500:
        return None
    if not re.fullmatch(r'[^.!?;:"“”\n,]+\?',question) or _RESERVED.search(question):
        return None
    markers=list(re.finditer(r"\bif\b",question,re.I))
    if len(markers)!=1:return None
    marker=markers[0]
    def span(a,b):
        while a<b and question[a].isspace():a+=1
        while b>a and question[b-1].isspace():b-=1
        return dict(start=a,end=b,text=question[a:b])
    lhs=span(0,marker.start());rhs=span(marker.end(),len(question)-1)
    if not lhs["text"] or not rhs["text"] or any(_SCOPE.search(v["text"]) or re.search(r"\band\b",v["text"],re.I) for v in (lhs,rhs)):
        return None
    if not re.match(r"^(?:am|is|are|do|does|did|can|could|may|must|should|will|would|has|have)\b",lhs["text"],re.I):
        return None
    goal_detail={};condition_detail={}
    goal=compile_atom(lhs["text"]+"?",nlp,question=True,request=True,detail=goal_detail)
    condition=compile_atom(rhs["text"]+".",nlp,request=True,detail=condition_detail)
    if goal is None or condition is None or condition[4]!="asserted":
        return None
    return dict(schema="sun-explicit-if-v1",operator="if",marker=span(*marker.span()),
                goal=dict(lhs,atom=goal,diagnostic=goal_detail),
                condition=dict(rhs,atom=condition,diagnostic=condition_detail,
                               status="hypothetical_condition_not_asserted"),
                reasoning_admission=False,index_write=False)


def contextual_reference_enabled():
    return (os.getenv("CPU_LLM_CONTEXTUAL_REFERENCE")=="1"
            and os.getenv("CPU_LLM_SEMANTIC_NODE")=="1"
            and os.getenv("CPU_LLM_LOGICAL_COMPILER")=="1")


def _bind_demonstrative_subject(question,scenario,clauses,nlp=None):
    """Narrow exact discourse binding; never choose a referent from B scores.

    The complete scenario must have one explicit definite topic, expressed
    only in independently compiled state/type assertions. Bare pronouns and
    event/possessive references are outside this contract.
    """
    if not contextual_reference_enabled() or not clauses or len(question)>500:
        return None
    if _SCOPE.search(question) or _RESERVED.search(question) or re.search(r'\band\b|[.!;:"“”\n,]',question,re.I):
        return None
    if any(not c.get("atom") or c["atom"][1] not in {"has_state","is_a"} or c["atom"][4]!="asserted" for c in clauses):
        return None
    topics={c["atom"][0] for c in clauses}
    if len(topics)!=1:return None
    topic=next(iter(topics))
    if not re.fullmatch(r"[a-z0-9-]+(?: [a-z0-9-]+){0,3}",topic):return None
    pattern=r"\s+".join(map(re.escape,topic.split()))
    witnesses=[]
    for c in clauses:
        if scenario[c["start"]:c["end"]]!=c["text"]:return None
        m=re.match(r"(?P<subject>the\s+"+pattern+r")\s+",c["text"],re.I)
        if not m:return None
        witnesses.append(dict(start=c["start"]+m.start("subject"),end=c["start"]+m.end("subject"),text=m["subject"]))
    m=re.match(r"^(?:is|are|does|do|can|may|must|should|could|might|will|would)\s+(?P<ref>(?P<dem>this|that)\s+"+pattern+r")\s+",question,re.I)
    if not m or len(re.findall(r"\b(?:this|that)\b",question,re.I))!=1:return None
    a,b=m.span("dem")
    canonical=question[:a]+"the"+question[b:]
    detail={}
    goal=compile_atom(canonical,nlp,question=True,request=True,detail=detail)
    if goal is None or goal[0]!=topic:return None
    a,b=m.span("ref")
    return dict(schema="sun-contextual-reference-v1",kind="explicit_demonstrative_subject",
                query_span=dict(start=a,end=b,text=question[a:b]),antecedents=witnesses,
                canonical_question=canonical,atom=goal,diagnostic=detail,
                status="request_local_binding",reasoning_admission=False,index_write=False)


def _explicit_conjunction(text,nlp,*,request=False):
    """Return exact component spans only if every independent clause compiles.

    No distributed subject, negation scope, condition, disjunction, modal,
    list item or inferred connective. The full source sentence remains proof
    provenance; no partially successful conjunction is admitted.
    """
    if not relation_compiler_enabled() or len(text)>1000 or _SCOPE.search(text) or _RESERVED.search(text) or re.search(r'[!?;:"“”\n,]',text):
        return None
    body=text[:-1] if text.endswith(".") else text
    joins=list(re.finditer(r"\s+and\s+",body,re.I))
    if not 1<=len(joins)<=3:return None
    bounds=[(0,joins[0].start()),*[(a.end(),b.start()) for a,b in zip(joins,joins[1:])],(joins[-1].end(),len(body))]
    results=[]
    for start,end in bounds:
        piece=body[start:end]
        if not piece or not re.match(r"(?:the |I\b|we\b)",piece,re.I):return None
        detail={}
        atom=compile_atom(piece,nlp,request=request,detail=detail)
        if atom is None or atom[4]!="asserted" or atom[3]:return None
        results.append(dict(atom=atom,start=start,end=end,text=piece,diagnostic=dict(detail,reason="compiled_explicit_conjunction_leaf")))
    return results


def compile_prompt(question,scenario,nlp=None):
    """Retain blocked clauses individually; never drop them from a proof."""
    goal_detail={};candidate_detail={}
    goal=compile_atom(question,nlp,question=True,request=True,detail=goal_detail)
    question_context=[]
    if goal is None and relation_compiler_enabled():
        # An explicit declarative prefix is a user assumption, not B evidence.
        # Never discard an uncompiled prefix or flatten multiple questions.
        qsegments=_sentences(question,nlp)
        if 2<=len(qsegments)<=4 and all(q.endswith(".") for _,_,q in qsegments[:-1]):
            a,b,last=qsegments[-1]
            if last.endswith("?") and re.match(r"^(?:am|is|are|do|does|did|can|could|may|must|should|will|would)\b",last,re.I):
                attempted=[]
                for start,end,quote in qsegments[:-1]:
                    d={};atom=compile_atom(quote,nlp,request=True,detail=d)
                    if atom is None or atom[4]!="asserted":break
                    attempted.append(dict(atom=atom,text=quote,start=start,end=end,status="user_supplied_assumption",origin="question_context",diagnostic=d))
                if len(attempted)==len(qsegments)-1:
                    d={};proposal=compile_atom(last,nlp,question=True,request=True,detail=d)
                    if proposal is not None:
                        goal=proposal;question_context=attempted
                        goal_detail=dict(reason="compiled_explicit_question_context",goal_span=[a,b],argument=d)
    conditional=compile_conditional_query(question,nlp) if goal is None else None
    if conditional is not None:
        goal=conditional["goal"]["atom"]
        goal_detail=dict(reason="compiled_explicit_conditional",structure=conditional)
    from cpu_llm.modal_binding import enabled as modal_binding_enabled, ambiguous_question, candidate_handoff
    candidate_options={"modal_roles":True} if modal_binding_enabled() and ambiguous_question(question) else {}
    candidate=_event(question,nlp,question=True,request=True,candidate=True,detail=candidate_detail,**candidate_options) if goal is None and not _RESERVED.search(question) else None
    clauses=list(question_context)
    if scenario:
        if len(scenario)>8000:
            return dict(schema=SCHEMA,goal=goal,assumptions=[],blocked=[dict(reason="input_budget")],status="unresolved_language",index_write=False)
        segments=_sentences(scenario,nlp)
        if len(segments)>MAX_CLAUSES:
            return dict(schema=SCHEMA,goal=goal,assumptions=[],blocked=[dict(reason="clause_budget")],status="unresolved_language",index_write=False)
        for start,end,quote in segments:
            clause_detail={}
            atom=compile_atom(quote,nlp,request=True,detail=clause_detail)
            leaves=_explicit_conjunction(quote,nlp,request=True) if atom is None else None
            if atom is None and not leaves and os.getenv("CPU_LLM_SUN_BLUEPRINT_COMPOSITION")=="1":
                from cpu_llm.semantic_blueprint_composition import shared_subject_conjunction
                leaves=shared_subject_conjunction(quote,nlp,compile_atom,request=True)
            if leaves and len(clauses)+len(leaves)<=MAX_CLAUSES:
                clauses.extend(dict(c,start=start+c["start"],end=start+c["end"],status="user_supplied_assumption") for c in leaves)
                continue
            clauses.append(dict(atom=atom,text=quote,start=start,end=end,status="user_supplied_assumption" if atom else "unresolved_clause",diagnostic=clause_detail))
    # Explicit request-local subject binding. The same constructor runs
    # during proof replay; no retrieved text rewrites the raw question.
    from cpu_llm.contextual_logic_binding import enabled as role_enabled,compile_reference
    role=None
    if goal is None and role_enabled() and scenario:
        role=compile_reference(question,scenario,segments,compile_atom,nlp)
        if role is not None:
            goal=role["goal"]
            clauses=role["clauses"]
            candidate=None
            goal_detail=dict(reason="compiled_typed_named_reference" if role["reference"]["kind"]=="explicit_named_subject" else "compiled_typed_family_reference",structure=role["reference"])
    if scenario and not question_context and conditional is None and os.getenv("CPU_LLM_SUN_BLUEPRINT_REFERENCES")=="1":
        from cpu_llm.semantic_blueprint_references import enabled as references_enabled,resolve
        if references_enabled() and (goal is None or any(c["atom"] is None for c in clauses)):
            discourse=resolve(question,scenario,segments,compile_atom,nlp,existing_goal=goal)
            if discourse is not None:
                goal=discourse["goal"];clauses=discourse["clauses"];candidate=None;role=discourse
                goal_detail=dict(reason="compiled_validated_discourse",structure=role["reference"])
    if len(clauses)>MAX_CLAUSES:
        return dict(schema=SCHEMA,goal=goal,assumptions=[],blocked=[dict(reason="clause_budget")],
                    goal_status="compiled" if goal else "unresolved_goal",status="unresolved_language",index_write=False)
    assumed=[c for c in clauses if c["atom"] is not None]
    blocked=[c for c in clauses if c["atom"] is None]
    reference=_bind_demonstrative_subject(question,scenario,clauses,nlp) if goal is None and not blocked else None
    if reference is not None:
        goal=reference["atom"]
        candidate=None
        goal_detail=dict(reason="compiled_contextual_reference",structure=reference)
    result=dict(schema=SCHEMA,goal=goal,goal_candidate=candidate,assumptions=assumed,blocked=blocked,goal_diagnostic=goal_detail,candidate_diagnostic=candidate_detail,scenario_rejection_counts=dict(Counter(c["diagnostic"].get("reason","unknown") for c in blocked)),
                goal_status="compiled" if goal else "ambiguous_modality" if candidate and candidate[4].startswith("unresolved:") else "unresolved_goal",
                status="ground_ready" if goal is not None and not blocked else "unresolved_language",
                index_write=False)
    if goal is None:
        modal_handoff=candidate_handoff(question,candidate)
        if modal_handoff is not None:result["modal_candidate_handoff"]=modal_handoff
    if conditional is not None:result["conditional_query"]=conditional
    if reference is not None:result["reference_binding"]=reference
    if role is not None:result["reference_binding"]=role["reference"]
    return result


def _bound_atom(text,nlp,*,cls,detail=None):
    """Compile the real class subject, then bind *only* its verified role.

    Do not ask the dependency model to parse an artificial placeholder.
    A repeated class description in the object position could denote a
    distinct individual, so withhold rather than guessing reflexivity.
    """
    parsed=compile_atom(text,nlp,detail=detail)
    if parsed is None:return None
    if parsed[0]!=cls:return _fail(detail,"variable_subject_role_mismatch")
    def ambiguous(value):
        if value==cls or value.startswith(("@request:","@bound:")):return True
        prefixes=("@roles:v1:","@target-role:v1:")
        for prefix in prefixes:
            if value.startswith(prefix):
                if not relation_compiler_enabled():return True
                try:
                    obj=json.loads(value[len(prefix):])
                    return not isinstance(obj,dict) or any(not isinstance(v,str) or ambiguous(v) for v in obj.values())
                except (ValueError,TypeError):return True
        return False
    if ambiguous(parsed[2]):return _fail(detail,"variable_object_identity_ambiguous")
    return (VAR,*parsed[1:])


def combined_rules_enabled():
    # Ingestion and proof replay must see the same source compiler flag.
    return os.getenv("CPU_LLM_COMBINED_RULES")=="1" and os.getenv("CPU_LLM_LOGICAL_COMPILER")=="1"


def _compile_if_unless(main,condition,exception,nlp,detail):
    """Conservative ground rule: IF antecedents AND explicit NOT exception."""
    head_detail={};head=compile_atom(main,nlp,detail=head_detail)
    if head is None:return _fail(detail,"head:"+head_detail.get("reason","unknown"))
    parts=re.split(r"\s+and\s+",condition,flags=re.I)
    if not 1<=len(parts)<=3:return _fail(detail,"premise_budget")
    premises=[]
    for part in parts:
        d={};p=compile_atom(part,nlp,detail=d)
        if p is None or p[4]!="asserted":return _fail(detail,"premise:"+d.get("reason","modality"))
        premises.append(p)
    d={};ex=compile_atom(exception,nlp,detail=d)
    if ex is None or ex[3] or ex[4]!="asserted" or re.search(r"\band\b",exception,re.I):
        return _fail(detail,"exception:"+d.get("reason","unsupported"))
    premises.append(negate(ex))
    if any(negate(p) in premises for p in premises):return _fail(detail,"conflicting_rule_conditions")
    if detail is not None:detail["reason"]="compiled_if_unless_rule"
    return dict(schema=SCHEMA,head=list(head),premises=[list(p) for p in dict.fromkeys(premises)],
                exceptions=[list(ex)],variable=False,marker="if")


def compile_rule(quote,nlp=None,*,detail=None):
    """Compile a complete source sentence. A single explicitly bound variable
    requires class membership; no bare generic 'you' or existential facts.
    """
    if not quote.endswith(".") or len(quote)>1000 or _RESERVED.search(quote):
        if relation_compiler_enabled():
            return _fail(detail,"source_clause_budget" if len(quote)>1000 else "source_reserved_identifier" if _RESERVED.search(quote) else "source_missing_terminal_period")
        return _fail(detail,"source_sentence_boundary_or_budget")
    body=quote[:-1].strip()
    if not body or any(ch in body for ch in '.!?;:"“”\n'):return _fail(detail,"source_nested_punctuation")
    if combined_rules_enabled():
        combined=re.fullmatch(r"(.+?) if (.+?), unless (.+)",body,re.I)
        if combined:
            if body.count(",")!=1 or any(_SCOPE.search(part) for part in combined.groups()):
                return _fail(detail,"combined_scope_ambiguous")
            return _compile_if_unless(*combined.groups(),nlp,detail)
    variable=False; cls=None
    if relation_compiler_enabled():
        # A generic reader is not a universal individual. Only an explicit
        # class condition licenses a guarded rule, and only the subject is
        # rewritten. Full quote replay uses the same constructor.
        addressed=re.fullmatch(r"If you are (?:a|an) (.+?), you (.+)",body,re.I)
        if addressed is None:
            reverse=re.fullmatch(r"You (.+?) if you are (?:a|an) (.+)",body,re.I)
            addressed=(reverse[2],reverse[1]) if reverse else None
        else:addressed=(addressed[1],addressed[2])
        if addressed is not None:
            cls=entity(addressed[0])
            if not cls or _SCOPE.search(addressed[1]):return _fail(detail,"policy_class_guard_unresolved")
            h=_bound_atom("the "+cls+" "+addressed[1],nlp,cls=cls,detail=detail)
            if h is None:return _fail(detail,"policy_class_head_unresolved")
            if detail is not None:detail["reason"]="compiled_explicit_policy_class_guard"
            return dict(schema=SCHEMA,head=list(h),premises=[[VAR,"is_a",cls,False,"asserted"]],
                        exceptions=[],variable=True,marker="if")
        # Every is an explicit universal. Discover a unique complete class /
        # predicate boundary using the existing exact compiler. Limit to
        # modal heads (relative antecedents handled by existing path).
        every=re.fullmatch(r"Every (.+)",body,re.I)
        if every and not _SCOPE.search(body) and not re.search(r"\bwho\b|\band\b",body,re.I):
            words=every[1].split();matches=[]
            for width in range(1,min(4,len(words)-1)+1):
                kind=entity(" ".join(words[:width]))
                if kind is None:continue
                h=_bound_atom("the "+kind+" "+" ".join(words[width:]),nlp,cls=kind)
                if h is not None and h[4].startswith("compositional:v1:"):
                    matches.append((kind,h))
            if len(matches)==1:
                cls,head=matches[0]
                if detail is not None:detail["reason"]="compiled_explicit_universal_modal"
                return dict(schema=SCHEMA,head=list(head),premises=[[VAR,"is_a",cls,False,"asserted"]],
                            exceptions=[],variable=True,marker="if")
    # Explicit quantified relative construction, limited to permission heads.
    quantified=re.fullmatch(r"(?:Every|Any) (.+?) who (.+?) (is (?:not )?(?:permitted|allowed) to .+)",body,re.I)
    if quantified:
        cls=entity(quantified[1])
        if not cls or len(cls.split())>4 or _SCOPE.search(cls):return _fail(detail,"quantifier_class_unresolved")
        body=f"If the {cls} {quantified[2]}, the {cls} {quantified[3]}"
        variable=True
    if not variable:
        # The source rule extension uses a separate ingestion-safe flag
        # (SUN itself need not be enabled while a KB is ingested).
        if os.getenv("CPU_LLM_CONTEXTUAL_LOGIC_BINDING")=="1" and os.getenv("CPU_LLM_LOGICAL_COMPILER")=="1":
            generic=re.fullmatch(r"(?:Every|Any) (.+?) who (.+)",body,re.I)
            if generic:
                cls=entity(generic[1])
                candidates=[]
                if cls and len(cls.split())<=4 and not _SCOPE.search(cls):
                    tail=generic[2]
                    for marker in re.finditer(r"\s+is\s+",tail,re.I):
                        left=tail[:marker.start()]
                        right=tail[marker.start():].strip()
                        a=_bound_atom("the "+cls+" "+left,nlp,cls=cls)
                        b=_bound_atom("the "+cls+" "+right,nlp,cls=cls)
                        if a and b and a[4]=="asserted" and b[4]=="asserted" and b[1] in {"has_state","is_a"}:
                            candidates.append((left,right))
                if len(candidates)!=1:return _fail(detail,"quantified_state_scope_unresolved")
                left,right=candidates[0]
                body=f"If the {cls} {left}, the {cls} {right}"
                variable=True
    # Explicit if-a/that-anaphora establishes a rule-local, single binder.
    bound=re.fullmatch(r"If (?:a|an) (.+?), that (.+)",body,re.I)
    if bound and not variable:
        # Find the exact repeated type at the front of the consequent;
        # never infer class identity from the embedding.
        matches=[]; attempted=[]
        for width in range(1,5):
            words=bound[1].split()
            if len(words)<=width:continue
            kind=" ".join(words[:width])
            if not entity(kind) or _SCOPE.search(kind):continue
            if not re.match(re.escape(kind)+r"\s+",bound[2],re.I):continue
            left=" ".join(words[width:]);right=bound[2][len(kind):].strip()
            kind_id=entity(kind)
            left_detail={};right_detail={}
            a=_bound_atom("the "+kind+" "+left,nlp,cls=kind_id,detail=left_detail)
            b=_bound_atom("the "+kind+" "+right,nlp,cls=kind_id,detail=right_detail)
            if a and b:matches.append((kind,left,right))
            else:attempted.append("premise:"+left_detail.get("reason","unknown") if not a else "head:"+right_detail.get("reason","unknown"))
        if len(matches)!=1:return _fail(detail,"quantifier_binding:"+attempted[0] if len(attempted)==1 and not matches else "quantifier_binding_ambiguous")
        kind,left,right=matches[0]
        cls=entity(kind);variable=True
        body=f"If the {cls} {left}, the {cls} {right}"
    lead=re.fullmatch(r"If (.+?), (.+)",body,re.I)
    trail=None if lead else re.fullmatch(r"(.+?) (only if|if|unless|except when) (.+)",body,re.I)
    if lead: condition,main=lead.groups(); marker="if"
    elif trail: main,marker,condition=trail.groups();marker=norm(marker)
    else: main=body;condition=None;marker=None
    head_detail={}
    head=_bound_atom(main,nlp,cls=cls,detail=head_detail) if variable else compile_atom(main,nlp,detail=head_detail)
    if head is None:return _fail(detail,"head:"+head_detail.get("reason","unknown"))
    premises=[];exceptions=[]
    if condition:
        for part in re.split(r"\s+and\s+",condition,flags=re.I):
            premise_detail={}
            a=_bound_atom(part,nlp,cls=cls,detail=premise_detail) if variable else compile_atom(part,nlp,detail=premise_detail)
            if a is None:return _fail(detail,"premise:"+premise_detail.get("reason","unknown"))
            if a[4]!="asserted":return _fail(detail,"premise_modality")
            premises.append(a)
        if not 1<=len(premises)<=4:return _fail(detail,"premise_budget")
    if marker=="only if":
        if len(premises)!=1 or variable or head[4]!="asserted":return _fail(detail,"necessary_condition_scope")
        head,premises=premises[0],[head]
    elif marker in {"unless","except when"}:
        if len(premises)!=1 or variable:return _fail(detail,"exception_scope")
        exceptions=list(premises);premises=[negate(premises[0])]
    if variable:
        if head[0]!=VAR or any(a[0]!=VAR for a in premises):return _fail(detail,"variable_role_scope")
        premises.insert(0,(VAR,"is_a",cls,False,"asserted"))
    if detail is not None:detail["reason"]="compiled_source_rule"
    return dict(schema=SCHEMA,head=list(head),premises=[list(a) for a in premises],
                exceptions=[list(a) for a in exceptions],variable=variable,marker=marker)


def compile_rules(quote,nlp=None,*,detail=None):
    """Same full-quote replay for ingestion, logical binding and Wisdom."""
    from cpu_llm.sun_source_structure import enabled,list_candidate,compile_list
    if enabled() and list_candidate(quote):
        return compile_list(quote,compile_rule,nlp,detail)
    rule=compile_rule(quote,nlp,detail=detail)
    if rule is not None:return [rule]
    if not quote.endswith("."):return []
    leaves=_explicit_conjunction(quote,nlp)
    shared=False
    if not leaves and os.getenv("CPU_LLM_SUN_BLUEPRINT_COMPOSITION")=="1":
        from cpu_llm.semantic_blueprint_composition import shared_subject_conjunction
        leaves=shared_subject_conjunction(quote,nlp,compile_atom);shared=bool(leaves)
    if not leaves:return []
    if detail is not None:detail.update(reason="compiled_shared_subject_conjunction" if shared else "compiled_explicit_conjunction",leaves=len(leaves))
    return [dict(schema=SCHEMA,head=list(c["atom"]),premises=[],exceptions=[],variable=False,marker=None) for c in leaves]


def _compile_source_quote(quote,nlp,detail=None):
    """Compile a complete parser-confirmed clause even when extraction lost its final period.

    The synthetic punctuation is used only for parsing. Provenance always
    retains the exact original quote and offsets. Incomplete dependency trees
    still fail closed, and the behavior is opt-in for the native shadow path.
    """
    rules=compile_rules(quote,nlp,detail=detail)
    if (rules or not relation_compiler_enabled()
            or os.getenv("CPU_LLM_SUN_COMPLETE_SOURCE_CLAUSES")!="1"
            or nlp is None or not quote or quote[-1] in ".!?;"):
        return rules
    try:
        parsed=nlp(quote)
        sentences=[s for s in parsed.sents if s.text.strip()]
        if len(sentences)!=1:
            return rules
        tokens=[t for t in parsed if not t.is_space]
        if not tokens or tokens[-1].pos_ in {"ADP","DET","AUX","CCONJ","SCONJ","PART"}:
            return rules
    except Exception:
        return rules
    retry_detail={}
    completed=compile_rules(quote+".",nlp,detail=retry_detail)
    if completed and detail is not None:
        detail.update(reason="compiled_parser_confirmed_terminal_omission",
                      original_terminal_reason=detail.get("reason"),
                      parser_confirmed=True)
    return completed


def source_compilation(text,nlp=None,*,observations=None):
    records=[];blocked=0;rejections=Counter()
    # Retain exact source spans and the complete original clause.
    from cpu_llm.sun_source_structure import enabled,list_candidate
    if enabled() and list_candidate(text):
        quote=text.strip();start=len(text)-len(text.lstrip())
        segments=[(start,start+len(quote),quote)]
    else:segments=_sentences(text,nlp)
    for start,end,quote in segments:
        detail={}
        rules=_compile_source_quote(quote,nlp,detail=detail)
        if observations is not None:
            from cpu_llm.sun_deep_trace import clause_observation,MAX_CLAUSE_OBSERVATIONS
            if len(observations["clauses"])<MAX_CLAUSE_OBSERVATIONS:
                observations["clauses"].append(clause_observation(quote,start,end,rules if rules else None,detail))
            else:observations["omitted"]+=1
        if rules:
            records.extend(dict(rule=rule,quote=quote,start=start,end=end) for rule in rules)
            if len(records)>MAX_RULES:
                return dict(schema=SCHEMA,source_sha256=sha256(text.encode()).hexdigest(),rules=[],blocked=blocked,blocked_reasons=dict(rejections),budget_exhausted=True)
        else:
            blocked+=1;rejections[detail.get("reason","unclassified_source_clause")]+=1
    return dict(schema=SCHEMA,source_sha256=sha256(text.encode()).hexdigest(),rules=records,blocked=blocked,blocked_reasons=dict(rejections),budget_exhausted=False)


def instantiate(rule,entities):
    """Finite, range-restricted grounding; type condition is NOT assumed."""
    def bind(a,e):
        return tuple(e if value==VAR else value for value in a)
    if not rule["variable"]:
        yield dict(head=tuple(rule["head"]),premises=tuple(map(tuple,rule["premises"])),exceptions=tuple(map(tuple,rule["exceptions"])))
        return
    for e in sorted(entities):
        yield dict(head=bind(rule["head"],e),premises=tuple(bind(a,e) for a in rule["premises"]),exceptions=tuple(bind(a,e) for a in rule["exceptions"]))


"""Shared source/request semantic representation, with a separate admission gate.

Dependency frames are observations of language, not facts. Only mechanically
checked, truth-preserving surface changes can reach the ground proof engine.
No prompt content is persisted, and no embedding score establishes identity.
"""
import re
import os
from hashlib import sha256
from cpu_llm.semantic_atoms import parse_atom, parse_clause, parse_goal

SCHEMA = "shared-semantic-graph-v1"
MAX_FRAMES = 24
_CONTRACTIONS = {"isn't":"is not","aren't":"are not","doesn't":"does not","don't":"do not"}
_CONTRACTION = re.compile(r"\b(?:"+"|".join(_CONTRACTIONS)+r")\b",re.I)
_SCOPE = re.compile(r"\b(?:if|unless|except|or|but|although|because|when|while|only|either|neither|not both)\b",re.I)


def expand(text):
    return _CONTRACTION.sub(lambda m: _CONTRACTIONS[m.group().lower()],text.replace("’","'"))


def source_clause(quote, *, enhanced=False):
    """Same compiler at ingest and independent proof replay."""
    compiled=parse_clause(quote)
    if compiled is not None or not enhanced:
        return compiled
    # No dropping modals, scope, modifiers or introducing lexical aliases.
    return parse_clause(expand(quote))


def _frame(atom, text, start, end, origin, **extra):
    return dict(subject=atom[0],predicate=atom[1],object=atom[2],
        polarity="negative" if atom[3] else "positive",modality=atom[4],
        text=text,start=start,end=end,origin=origin,representation="reviewed_atom",
        reasoning_admission=False,**extra)


def _dependency_frames(text, origin, nlp):
    if nlp is None:
        return []
    from cpu_llm.query_dictionary import lexical_binding_enabled
    from cpu_llm.kb_lexicon import enabled as kb_lexicon_enabled
    lexical=lexical_binding_enabled() or kb_lexicon_enabled()
    doc=nlp(text)
    noun_spans={c.root.i:c for c in doc.noun_chunks}
    frames=[]
    def endpoint(token):
        span=noun_spans.get(token.i)
        return dict(text=span.text,start=span.start_char,end=span.end_char) if span is not None else dict(text=token.text,start=token.idx,end=token.idx+len(token.text))
    for sent in doc.sents:
        for verb in sent:
            if verb.pos_ not in {"VERB","AUX"} or verb.dep_ in {"aux","auxpass","cop"}:
                continue
            children=list(verb.children)
            roles=[]
            for token in children:
                if token.dep_ in {"nsubj","nsubjpass","csubj","csubjpass","dobj","obj","attr","acomp","oprd","dative"}:
                    roles.append(dict(role=token.dep_,**endpoint(token)))
                elif lexical and token.dep_=="prt":
                    roles.append(dict(role="prt",text=token.text,start=token.idx,end=token.idx+len(token.text)))
                elif token.dep_ in {"prep","agent"}:
                    roles.extend(dict(role=token.dep_+":"+token.lemma_,**endpoint(t)) for t in token.children if t.dep_ in {"pobj","pcomp"})
            subjects=[r["text"] for r in roles if r["role"]=="nsubj"]
            objects=[r["text"] for r in roles if r["role"] in {"dobj","obj","attr","acomp"}]
            # Do not flatten passive, ambiguous multi-argument or subordinate roles.
            qualifiers=[dict(text=t.text,start=t.idx,end=t.idx+len(t.text),dependency=t.dep_) for t in sent
                        if t.dep_ in {"neg","mark","aux","auxpass","cc","advmod"} or _SCOPE.fullmatch(t.text)]
            frames.append(dict(subject=subjects[0] if len(subjects)==1 else None,
                predicate=verb.lemma_.casefold(),object=objects[0] if len(objects)==1 else None,
                roles=roles,qualifiers=qualifiers,polarity="unresolved",modality="unresolved",
                text=sent.text,start=sent.start_char,end=sent.end_char,predicate_start=verb.idx,
                predicate_end=verb.idx+len(verb.text),origin=origin,representation="dependency_candidate",
                reasoning_admission=False))
            # Extra parser-observed attachment metadata only for the research contract.
            if os.getenv("CPU_LLM_STIR_CONTRACT")=="1":
                frames[-1].update(predicate_dependency=verb.dep_,predicate_pos=verb.pos_,
                                  predicate_head_start=verb.head.idx)
            if len(frames)>=MAX_FRAMES:
                return frames
    return frames


def source_graph(text, nlp=None):
    frames=[]
    for m in re.finditer(r"[^\n.!?]+(?:[.!?]+|$|(?=\n))",text):
        quote=m.group().strip()
        start=m.start()+len(m.group())-len(m.group().lstrip())
        c=source_clause(quote,enhanced=True)
        if c:
            frames.append(_frame(c["head"],quote,start,start+len(quote),"source_candidate",
                                 premises=c["premises"],exceptions=c["exceptions"],condition_marker=c["marker"]))
    result=dict(schema=SCHEMA,origin="source_candidate",source_sha256=sha256(text.encode()).hexdigest(),
                frames=(frames+_dependency_frames(text,"source_candidate",nlp))[:MAX_FRAMES],parser="dependency+ground" if nlp is not None else "ground")
    from cpu_llm.compositional_semantics import enabled,inspect_composition
    if enabled():
        result["compositional_ir"]=inspect_composition(text,result["frames"])
    from cpu_llm.query_dictionary import lexical_binding_enabled,frame_action_senses
    if lexical_binding_enabled():
        result["lexical_action_senses"]=frame_action_senses(text,result["frames"])
    from cpu_llm.kb_lexicon import enabled as kb_lexicon_enabled,observe
    if kb_lexicon_enabled():
        result["kb_lexicon"]=observe(text,result["frames"])
    if os.getenv("CPU_LLM_LOGICAL_COMPILER")=="1":
        from cpu_llm.logical_compiler import source_compilation
        from cpu_llm.sun_deep_trace import relation_enabled
        observations=dict(clauses=[],omitted=0) if relation_enabled() else None
        result["logical_compilation"]=source_compilation(text,nlp,**({"observations":observations} if observations is not None else {}))
        if observations is not None:result["logical_clause_observations"]=observations
    return result


def _scenario(text):
    if not isinstance(text,str) or len(text)>8000:
        return None
    clauses=[m for m in re.finditer(r"[^.\n]+",text) if m.group().strip()]
    if not 1<=len(clauses)<=32:
        return None
    out=[]
    for match in clauses:
        clause=match.group().strip()
        start=match.start()+len(match.group())-len(match.group().lstrip())
        normalized=expand(clause)
        direct=parse_atom(normalized)
        parts=[normalized] if direct else []
        # Only fully explicit AND-coordinated complete independent atoms.
        # No splitting OR, scope-bearing conditions, or shared-subject guesses.
        if not parts and not _SCOPE.search(normalized):
            parts=re.split(r"\s+and\s+",normalized,flags=re.I)
            if len(parts)<2 or len(parts)>8:
                return None
        if not parts:
            return None
        for part in parts:
            parsed=parse_atom(part)
            if not parsed or parsed["modality"]!="asserted":
                return None
            out.append(dict(atom=parsed["atom"],text=clause,normalized=part,
                            status="user_supplied_assumption",start=start,end=start+len(clause)))
        if len(out)>32:
            return None
    return out


def _goal(question):
    normalized=expand(question.strip())
    a=parse_goal(normalized)
    if a is not None:
        return a,normalized
    # A polar entailment question whose embedded clause is itself exact.
    m=re.fullmatch(r"Does that mean (.+)\?",normalized,re.I)
    if m:
        parsed=parse_atom(m[1])
        if parsed and parsed["modality"]=="asserted" and not parsed["atom"][3]:
            return parsed["atom"],m[1]
    return None,normalized


def prompt_graph(question, scenario=None, nlp=None):
    """Ephemeral query graph; original strings preserved for independent replay."""
    goal,normalized=_goal(question)
    assumed=[] if scenario is None else _scenario(scenario)
    frames=[]
    if goal:
        frames.append(_frame(goal,question,0,len(question),"query_goal"))
    if assumed is not None and scenario is not None:
        for a in assumed:
            frames.append(_frame(a["atom"],a["text"],a["start"],a["end"],"user_assumption",
                                 normalized=a["normalized"]))
    frames+=_dependency_frames(question,"query_goal",nlp)
    if scenario is not None:
        frames+=_dependency_frames(scenario,"user_assumption",nlp)
    # Candidates can be useful even when compilation fails. Never partial-assume.
    result=dict(schema=SCHEMA,index_write=False,goal=goal,normalized_question=normalized,
                assumptions=assumed,frames=frames[:MAX_FRAMES],parser="dependency+ground" if nlp is not None else "ground",
                status="ground_ready" if goal is not None and assumed is not None else "unresolved_language")
    return result


def align_candidates(prompt, stored, graph):
    """Compare like roles via the real VectorPrism channel metrics.

    Prioritize exact structure and then dense association. Other channels are
    exposed separately; their differently-scaled scores are never summed.
    Results are advisory, not admitted for proof, and source vectors are reused.
    """
    import math
    from cpu_llm.connection_channels import CHANNEL_SLICES,channel_similarity,_vector
    query_frames=[f for f in prompt["frames"] if f.get("subject") and f.get("object")][:12]
    phrases=list(dict.fromkeys(f[k] for f in query_frames for k in ("subject","object")))
    vectors={}
    if phrases and graph.encode_texts is not None:
        encoded=graph.encode_texts(phrases)
        if len(encoded)==len(phrases):
            vectors={p:_vector(v) for p,v in zip(phrases,encoded)}
    candidates=[]
    for source in stored:
        sv={p:_vector(v) for p,v in source.get("endpoint_tensors",{}).items()}
        for frame in source["frames"]:
            if not frame.get("subject") or not frame.get("object"):
                continue
            for q in query_frames:
                # Match structural direction/role, not opposite or reversed assertions.
                same_predicate=q["predicate"]==frame["predicate"]
                exact_roles=all(q[k].casefold()==frame[k].casefold() for k in ("subject","object"))
                if not same_predicate and not exact_roles:
                    continue
                signals={}
                for name in CHANNEL_SLICES:
                    scores=[]
                    for role in ("subject","object"):
                        left,right=vectors.get(q[role]),sv.get(frame[role])
                        score=channel_similarity(name,left,right,graph.causal_matrix) if graph.enabled_channels.get(name) and left is not None and right is not None else None
                        scores.append(score if score is not None and math.isfinite(score) else None)
                    threshold=graph.thresholds.get(name)
                    signals[name]=dict(subject=scores[0],object=scores[1],enabled=bool(graph.enabled_channels.get(name)),threshold=threshold,
                        status="disabled" if not graph.enabled_channels.get(name) else "unavailable" if None in scores else "uncalibrated" if threshold is None else "scored")
                dense=signals["dense"]
                rank=(int(same_predicate and exact_roles),int(same_predicate),min(dense["subject"],dense["object"]) if dense["subject"] is not None and dense["object"] is not None else -2)
                candidates.append((rank,dict(document_id=source["document_id"],source_span=[frame["start"],frame["end"]],
                    query_origin=q["origin"],query_predicate=q["predicate"],source_predicate=frame["predicate"],
                    query_roles={k:q[k] for k in ("subject","object")},source_roles={k:frame[k] for k in ("subject","object")},
                    query_polarity=q["polarity"],source_polarity=frame["polarity"],
                    query_modality=q["modality"],source_modality=frame["modality"],
                    exact_roles=exact_roles,same_predicate=same_predicate,channels=signals,reasoning_admission=False)))
    candidates.sort(key=lambda c:c[0],reverse=True)
    return [c[1] for c in candidates[:12]]


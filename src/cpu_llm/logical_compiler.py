"""Proof-oriented projection of the shared semantic graph.

Open predicate vocabulary uses the existing dependency parser. Full token
coverage, exact roles, tense, scope and explicit quantification are required;
embedding proximity never asserts identity. No model is downloaded here.
"""
import re
from hashlib import sha256
from cpu_llm.semantic_atoms import entity, parse_atom, parse_goal, negate, VERBS, norm

SCHEMA="semantic-logical-compiler-v1"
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


def _np(token, *, request, variable):
    children=list(token.subtree)
    if token.pos_=="PRON":
        if len(children)!=1: return None
        name=_identity(token.text,request=request,variable=variable)
        return (name,{token.i}) if name else None
    if token.pos_ not in {"NOUN","PROPN"}:
        return None
    if any(t!=token and (t.dep_ not in {"det","compound","amod","nummod","flat","name"} or t.pos_ not in {"DET","NOUN","PROPN","ADJ","NUM"}) for t in children):
        return None
    ids={t.i for t in children}
    if max(ids)-min(ids)+1!=len(ids): return None
    phrase=" ".join(t.text for t in sorted(children,key=lambda t:t.i))
    definite=norm(phrase).startswith("the ")
    if not definite and not all(t.pos_=="PROPN" for t in children):
        return None  # generic and existential noun phrases are not individuals
    name=_identity(phrase,request=request,variable=variable) if definite else ("@name:"+entity(phrase) if entity(phrase) else None)
    return (name,ids) if name else None


def _event(text,nlp,*,question=False,request=False,variable=False,action=False,candidate=False):
    """Compile a complete single dependency tree (including explicit passive).

    action=True parses a synthetic 'the actor must VERB ...' wrapper solely
    to recover the role-complete action. The wrapper supplies no modality fact.
    """
    if nlp is None or len(text)>500 or _SCOPE.search(text):
        return None
    doc=nlp(text)
    sentences=list(doc.sents)
    if len(sentences)!=1: return None
    sent=sentences[0]; root=sent.root
    if root.pos_!="VERB" or not re.fullmatch(r"[a-z][a-z-]*",root.lemma_.casefold()): return None
    children=list(root.children)
    subjects=[t for t in children if t.dep_ in {"nsubj","nsubjpass"}]
    if len(subjects)!=1: return None
    subject=_np(subjects[0],request=request,variable=variable)
    if subject is None: return None
    used={root.i}|subject[1]
    sub=subject[0]; obj="@intransitive"
    auxiliaries=[t for t in children if t.dep_ in {"aux","auxpass"}]
    negatives=[t for t in children if t.dep_=="neg"]
    if len(negatives)>1 or any(norm(t.text) not in {"not","n't"} for t in negatives): return None
    used.update(t.i for t in auxiliaries+negatives)
    modality="asserted"
    passive=subjects[0].dep_=="nsubjpass"
    direct=[t for t in children if t.dep_ in {"dobj","obj"}]
    if passive:
        # Past eventive passive only, with an explicit agent, no aspect loss.
        if len(auxiliaries)!=1 or norm(auxiliaries[0].text) not in {"was","were"} or root.tag_!="VBN" or direct:return None
        agents=[t for t in children if t.dep_=="agent" and norm(t.text)=="by"]
        if len(agents)!=1:return None
        agent=[t for t in agents[0].children if t.dep_=="pobj"]
        if len(agent)!=1:return None
        actor=_np(agent[0],request=request,variable=variable)
        if actor is None:return None
        sub,obj=actor[0],sub
        used|=actor[1]|{agents[0].i}
        tense="past"
    else:
        if len(direct)>1:return None
        if direct:
            target=_np(direct[0],request=request,variable=variable)
            if target is None:return None
            obj=target[0];used|=target[1]
        if action:
            if len(auxiliaries)!=1 or norm(auxiliaries[0].text)!="must" or root.tag_!="VB" or negatives:return None
            tense="action"
        elif auxiliaries:
            if len(auxiliaries)!=1 or root.tag_!="VB":return None
            aux=norm(auxiliaries[0].text)
            if aux in {"do","does","did"}:
                if not question and not negatives:return None
                tense="past" if aux=="did" else "present"
            elif candidate and aux in {"can","could","may","might","must","shall","should","will","would"}:
                tense="action";modality="unresolved:"+aux
            else:
                return None  # modal/aspect scope is not silently discarded
        else:
            if question or root.tag_ not in {"VBD","VBZ","VBP"}:return None
            tense="past" if root.tag_=="VBD" else "present"
    # All lexical tokens must have a role; modifiers, adjuncts, particle verbs,
    # embedded clauses and coordination are held, not flattened.
    final="?" if question else "."
    for t in sent:
        if t.i in used:continue
        if t.i==sent.end-1 and t.text==final:continue
        return None
    if question and (not auxiliaries or auxiliaries[0].i>=subjects[0].i or negatives):
        return None  # negated polar questions have pragmatic scope ambiguity
    return (sub,"event:"+root.lemma_.casefold()+":"+tense,obj,bool(negatives),modality)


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
    if nlp is not None:
        event=_event("The semantic action actor must "+action_text+".",nlp,action=True)
        if event is not None:
            return (subject,event[1],event[2],negative,"permission")
    # CPU-only exact controlled-action fallback; no unknown lexical guesses.
    p=parse_atom("The semantic action actor must "+action_text)
    if p and p["modality"]=="must":
        return (subject,"event:"+VERBS[p["predicate"]][0].replace(" ","-")+":action",p["atom"][2],negative,"permission")
    return None


def compile_atom(text,nlp=None,*,question=False,request=False,variable=False):
    from cpu_llm.semantic_query_graph import expand
    text=expand(text.strip())
    if not text or len(text)>500 or _SCOPE.search(text) or (not variable and _RESERVED.search(text)):return None
    if question and not text.endswith("?"):return None
    if not question and text.endswith("."):text=text[:-1].strip()
    permission=_permission(text,nlp,request=request,variable=variable,question=question)
    if permission:return permission
    # The reviewed parser handles state/type/known relations. Preserve its
    # existing semantics, introducing only explicit request-local identity.
    canonical=_substitute_subject(text,request,question)
    if question:
        a=parse_goal(canonical)
    else:
        parsed=parse_atom(canonical)
        a=parsed["atom"] if parsed else None
    if a and a[4]=="asserted":
        return _specialize(a,request,variable)
    # First-person subjects are resolved on the original dependency tree,
    # not by injecting a globally named entity into the persistent graph.
    return _event(text if question else text+".",nlp,question=question,request=request,variable=variable)


def _sentences(text,nlp):
    # Preserve exact provenance; sentence parsing is used only for boundaries.
    if nlp is not None:
        return [(s.start_char,s.end_char,s.text) for s in nlp(text).sents if s.text.strip()]
    return [(m.start()+len(m.group())-len(m.group().lstrip()),m.end()-len(m.group())+len(m.group().rstrip()),m.group().strip())
            for m in re.finditer(r"[^\n.!?]+(?:[.!?]+|$|(?=\n))",text) if m.group().strip()]


def compile_prompt(question,scenario,nlp=None):
    """Retain blocked clauses individually; never drop them from a proof."""
    goal=compile_atom(question,nlp,question=True,request=True)
    candidate=_event(question,nlp,question=True,request=True,candidate=True) if goal is None and not _RESERVED.search(question) else None
    clauses=[]
    if scenario:
        if len(scenario)>8000:
            return dict(schema=SCHEMA,goal=goal,assumptions=[],blocked=[dict(reason="input_budget")],status="unresolved_language",index_write=False)
        segments=_sentences(scenario,nlp)
        if len(segments)>MAX_CLAUSES:
            return dict(schema=SCHEMA,goal=goal,assumptions=[],blocked=[dict(reason="clause_budget")],status="unresolved_language",index_write=False)
        for start,end,quote in segments:
            atom=compile_atom(quote,nlp,request=True)
            clauses.append(dict(atom=atom,text=quote,start=start,end=end,status="user_supplied_assumption" if atom else "unresolved_clause"))
    assumed=[c for c in clauses if c["atom"] is not None]
    blocked=[c for c in clauses if c["atom"] is None]
    return dict(schema=SCHEMA,goal=goal,goal_candidate=candidate,assumptions=assumed,blocked=blocked,
                goal_status="compiled" if goal else "ambiguous_modality" if candidate and candidate[4].startswith("unresolved:") else "unresolved_goal",
                status="ground_ready" if goal is not None and not blocked else "unresolved_language",
                index_write=False)


def compile_rule(quote,nlp=None):
    """Compile a complete source sentence. A single explicitly bound variable
    requires class membership; no bare generic 'you' or existential facts.
    """
    if not quote.endswith(".") or len(quote)>1000 or _RESERVED.search(quote):return None
    body=quote[:-1].strip()
    if not body or any(ch in body for ch in '.!?;:"“”\n'):return None
    variable=False; cls=None
    # Explicit quantified relative construction, limited to permission heads.
    quantified=re.fullmatch(r"(?:Every|Any) (.+?) who (.+?) (is (?:not )?(?:permitted|allowed) to .+)",body,re.I)
    if quantified:
        cls=entity(quantified[1])
        if not cls or len(cls.split())>4 or _SCOPE.search(cls):return None
        body=f"If {VAR_SURFACE} {quantified[2]}, {VAR_SURFACE} {quantified[3]}"
        variable=True
    # Explicit if-a/that-anaphora establishes a rule-local, single binder.
    bound=re.fullmatch(r"If (?:a|an) (.+?), that (.+)",body,re.I)
    if bound and not variable:
        # Find the exact repeated type at the front of the consequent;
        # never infer class identity from the embedding.
        matches=[]
        for width in range(1,5):
            words=bound[1].split()
            if len(words)<=width:continue
            kind=" ".join(words[:width])
            if not entity(kind) or _SCOPE.search(kind):continue
            if not re.match(re.escape(kind)+r"\s+",bound[2],re.I):continue
            left=" ".join(words[width:]);right=bound[2][len(kind):].strip()
            a=compile_atom(VAR_SURFACE+" "+left,nlp,variable=True)
            b=compile_atom(VAR_SURFACE+" "+right,nlp,variable=True)
            if a and b:matches.append((kind,left,right))
        if len(matches)!=1:return None
        kind,left,right=matches[0]
        cls=entity(kind);variable=True
        body=f"If {VAR_SURFACE} {left}, {VAR_SURFACE} {right}"
    lead=re.fullmatch(r"If (.+?), (.+)",body,re.I)
    trail=None if lead else re.fullmatch(r"(.+?) (only if|if|unless|except when) (.+)",body,re.I)
    if lead: condition,main=lead.groups(); marker="if"
    elif trail: main,marker,condition=trail.groups();marker=norm(marker)
    else: main=body;condition=None;marker=None
    head=compile_atom(main,nlp,variable=variable)
    if head is None:return None
    premises=[];exceptions=[]
    if condition:
        for part in re.split(r"\s+and\s+",condition,flags=re.I):
            a=compile_atom(part,nlp,variable=variable)
            if a is None or a[4]!="asserted":return None
            premises.append(a)
        if not 1<=len(premises)<=4:return None
    if marker=="only if":
        if len(premises)!=1 or variable or head[4]!="asserted":return None
        head,premises=premises[0],[head]
    elif marker in {"unless","except when"}:
        if len(premises)!=1 or variable:return None
        exceptions=list(premises);premises=[negate(premises[0])]
    if variable:
        if head[0]!=VAR or any(a[0]!=VAR for a in premises):return None
        premises.insert(0,(VAR,"is_a",cls,False,"asserted"))
    return dict(schema=SCHEMA,head=list(head),premises=[list(a) for a in premises],
                exceptions=[list(a) for a in exceptions],variable=variable,marker=marker)


def source_compilation(text,nlp=None):
    records=[];blocked=0
    # Retain exact source spans and the complete original clause.
    for start,end,quote in _sentences(text,nlp):
        rule=compile_rule(quote,nlp)
        if rule is not None:
            records.append(dict(rule=rule,quote=quote,start=start,end=end))
            if len(records)>MAX_RULES:
                return dict(schema=SCHEMA,source_sha256=sha256(text.encode()).hexdigest(),rules=[],blocked=blocked,budget_exhausted=True)
        else:blocked+=1
    return dict(schema=SCHEMA,source_sha256=sha256(text.encode()).hexdigest(),rules=records,blocked=blocked,budget_exhausted=False)


def instantiate(rule,entities):
    """Finite, range-restricted grounding; type condition is NOT assumed."""
    def bind(a,e):
        return tuple(e if value==VAR else value for value in a)
    if not rule["variable"]:
        yield dict(head=tuple(rule["head"]),premises=tuple(map(tuple,rule["premises"])),exceptions=tuple(map(tuple,rule["exceptions"])))
        return
    for e in sorted(entities):
        yield dict(head=bind(rule["head"],e),premises=tuple(bind(a,e) for a in rule["premises"]),exceptions=tuple(bind(a,e) for a in rule["exceptions"]))

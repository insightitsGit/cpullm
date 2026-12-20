"""Request-local discourse binding for typed, explicitly scoped referents.

No name/gender inference, B-selected coreference, global entity merge or
prompt persistence. A single narrow discourse constructor is independently
replayed by the existing logical compiler and Wisdom.
"""
import os
import re
import json
from hashlib import sha256
from cpu_llm.semantic_blueprint import enabled as blueprint_enabled

FLAG="CPU_LLM_SUN_BLUEPRINT_REFERENCES"
SCHEMA="sun-blueprint-reference-v1"
_PLACEHOLDER="the contextual referent"
# The gendered kinship words license a conventional grammatical reference
# candidate, not a gender assertion. Unspecified names require an explicit
# pronoun declaration. No plural/singular-they or gender inference from names.
_SUBJECT=re.compile(r"^(?P<ref>(?i:my (?P<kin>mother|father|sister|brother|friend))(?: (?P<name>[A-Z][a-zA-Z-]{1,39}))?)\s+")
_PRON_SUBJECT=re.compile(r"^(?P<ref>she|he)\s+",re.I)
_QUESTION=re.compile(r"^(?i:is|does|do|can|may|must|should|could|will|would)\s+")
_PRON=re.compile(r"\b(?:she|he|her|him|his|hers|they|them|their|theirs|it|its|herself|himself|themself|themselves)\b",re.I)
_DECL=re.compile(r"(?P<pronoun>She|He) refers to (?P<ref>my (?:mother|father|sister|brother|friend)(?: [A-Z][a-zA-Z-]{1,39})?)\.",re.I)
_RECIPIENT=re.compile(r"\b(?:send|give|lend|show|offer)\s+(?P<ref>her|him)\s+",re.I)
_LOCAL_STATES={"has_state","is_a","lives_in"}


def enabled():
    return (os.getenv(FLAG)=="1" and blueprint_enabled()
            and os.getenv("CPU_LLM_SEMANTIC_NODE")=="1"
            and os.getenv("CPU_LLM_CONTEXTUAL_LOGIC_BINDING")=="1")


def dative_enabled():
    # Role-preserving parser feature is ingestion-safe (no local identities
    # or pronoun guesses). Identical flag state on independent source replay.
    return os.getenv(FLAG)=="1" and blueprint_enabled()


def _id(match):
    kin=match["kin"].casefold()
    if match["name"]:
        return "@request:person:"+kin+":"+sha256(match["name"].encode()).hexdigest()
    if kin in {"mother","father","sister","brother"}:return "@request:family:"+kin
    return None


def _span(text,match,offset=0):
    a,b=match.span("ref")
    return dict(start=offset+a,end=offset+b,text=text[a:b])


def _same(match,key):
    return match is not None and _id(match)==key


def _subject_atom(text,start,end,key,compiler,nlp,question=False):
    canonical=text[:start]+_PLACEHOLDER+text[end:]
    d={};atom=compiler(canonical,nlp,question=question,request=True,detail=d)
    if not atom or atom[0]!="contextual referent" or "contextual referent" in atom[2]:return None
    return (key,*atom[1:])


def _recipient_atom(text,match,key,compiler,nlp):
    a,b=match.span("ref")
    canonical=text[:a]+_PLACEHOLDER+text[b:]
    if nlp is not None:
        # Preserve the original dependency role. Replacing a pronoun with
        # a multiword NP changed the native parse in run 41.
        from cpu_llm.logical_compiler import _compile_local_dative
        atom=_compile_local_dative(text,nlp,(a,b))
    else:
        # Retain controlled fallback contract, never claim a native parse.
        atom=compiler(canonical,nlp,request=True)
    if not atom or atom[0]!="@request:individual" or not atom[4].startswith("compositional:v1:") or not atom[2].startswith("@roles:v1:"):
        return None
    if not atom[1].startswith(("event:send:","event:give:","event:lend:","event:show:","event:offer:")):return None
    try:roles=json.loads(atom[2][len("@roles:v1:"):])
    except (ValueError,TypeError):return None
    if not isinstance(roles,dict) or roles.get("recipient")!="contextual referent":return None
    if any(not isinstance(v,str) or "contextual referent" in v for k,v in roles.items() if k!="recipient"):return None
    roles["recipient"]=key
    return (*atom[:2],"@roles:v1:"+json.dumps(roles,sort_keys=True,separators=(",",":")),*atom[3:])


def resolve(question,scenario,segments,compiler,nlp,existing_goal=None):
    """A-only single-referent discourse. All clauses must replay or abstain.

    First sentence explicitly types one family/named person. Subsequent
    clauses must concern that exact person, a compatible subject pronoun,
    or a fully covered first-person modal action with an explicit dative
    recipient. No unresolved/extra clause is discarded.
    """
    if not enabled() or not scenario or not 1<=len(segments)<=12 or len(question)>500 or len(scenario)>8000:return None
    if _PLACEHOLDER in (question+" "+scenario).casefold() or "@" in question+scenario:return None
    # Only engage when a third-person pronoun is actually present.
    if not _PRON.search(question+" "+scenario):return None
    a,b,first=segments[0]
    match=_SUBJECT.match(first)
    if not match or scenario[a:b]!=first or _PRON.search(first):return None
    key=_id(match)
    if not key:return None
    initial=_subject_atom(first,*match.span("ref"),key,compiler,nlp)
    if not initial or initial[1]!="is_a" or initial[3] or initial[4]!="asserted":return None
    kin=match["kin"].casefold()
    pronoun={"mother":"she","sister":"she","father":"he","brother":"he"}.get(kin)
    basis="explicit_kinship_grammatical_reference" if pronoun else None
    antecedent=_span(first,match,a)
    witness=dict(atom=initial,start=a,end=b,text=first)
    declarations=[];bindings=[]
    clauses=[dict(atom=initial,text=first,start=a,end=b,status="user_supplied_assumption",diagnostic=dict(reason="compiled_reference_type_witness"))]
    for start,end,quote in segments[1:]:
        if scenario[start:end]!=quote:return None
        declared=_DECL.fullmatch(quote)
        if declared:
            # Declaration must precede usage and name the same explicit
            # referent. It is a discourse instruction, not a B fact.
            ref=_SUBJECT.match(declared["ref"]+" ")
            if not _same(ref,key) or declarations or bindings:return None
            requested=declared["pronoun"].casefold()
            pronoun=requested;basis="explicit_user_pronoun_declaration"
            declarations.append(dict(start=start,end=end,text=quote,reasoning_admission=False))
            continue
        explicit=_SUBJECT.match(quote)
        pm=_PRON_SUBJECT.match(quote)
        rm=_RECIPIENT.search(quote)
        pronouns=list(_PRON.finditer(quote))
        if explicit:
            if not _same(explicit,key) or pronouns:return None
            atom=_subject_atom(quote,*explicit.span("ref"),key,compiler,nlp)
            if not atom or atom[1] not in _LOCAL_STATES or atom[4]!="asserted":return None
            if atom[1]=="is_a" and (atom[3] or atom[2]!=initial[2]):return None
            reason="compiled_explicit_local_reference"
        elif pm:
            if len(pronouns)!=1 or pm["ref"].casefold()!=pronoun:return None
            atom=_subject_atom(quote,*pm.span("ref"),key,compiler,nlp)
            if not atom or atom[1] not in _LOCAL_STATES or atom[4]!="asserted":return None
            if atom[1]=="is_a" and (atom[3] or atom[2]!=initial[2]):return None
            bindings.append(dict(origin="scenario",role="subject",span=_span(quote,pm,start),basis=basis,reasoning_admission=False))
            reason="compiled_discourse_subject"
        elif rm and len(pronouns)==1 and pronouns[0].span()==rm.span("ref"):
            if rm["ref"].casefold()!={"she":"her","he":"him"}.get(pronoun):return None
            if not re.match(r"^I\s+",quote,re.I):return None
            atom=_recipient_atom(quote,rm,key,compiler,nlp)
            if not atom:return None
            bindings.append(dict(origin="scenario",role="recipient",span=_span(quote,rm,start),basis=basis,reasoning_admission=False))
            reason="compiled_discourse_recipient"
        else:
            # Deliberately no generic "unique people" heuristic. Other
            # clauses may introduce a competing subject/object or speaker.
            return None
        clauses.append(dict(atom=atom,text=quote,start=start,end=end,status="user_supplied_assumption",diagnostic=dict(reason=reason)))
    if any((*c["atom"][:3],not c["atom"][3],c["atom"][4]) in {x["atom"] for x in clauses} for c in clauses):return None
    qm=_QUESTION.match(question)
    goal=existing_goal;query_span=None
    if qm:
        tail=question[qm.end():];explicit=_SUBJECT.match(tail);pm=_PRON_SUBJECT.match(tail)
        if explicit or pm:
            chosen=explicit or pm
            if explicit and (not _same(explicit,key) or _PRON.search(question)):return None
            if pm and (pm["ref"].casefold()!=pronoun or len(list(_PRON.finditer(question)))!=1):return None
            x,y=chosen.span("ref")
            goal=_subject_atom(question,qm.end()+x,qm.end()+y,key,compiler,nlp,question=True)
            if not goal or goal[1] not in _LOCAL_STATES or goal[4]!="asserted":return None
            query_span=_span(tail,chosen,qm.end())
            if pm:bindings.append(dict(origin="question",role="subject",span=query_span,basis=basis,reasoning_admission=False))
    if not goal or not bindings or (goal[0]!=key and _PRON.search(question)):return None
    ref=dict(schema=SCHEMA,kind="validated_local_discourse",antecedents=[antecedent],type_witnesses=[witness],
             reference_bindings=bindings,declarations=declarations,query_span=query_span,atom=goal,
             status="request_local_binding",reasoning_admission=False,index_write=False)
    return dict(goal=goal,clauses=clauses,reference=ref)

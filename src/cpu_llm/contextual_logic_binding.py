"""Scoped A/B bridge for explicitly typed request-local family referents.

This is a narrow reviewed grammar, not general coreference or entity linking.
Only explicit A declarations license a local subject; only independently
replayed, type-guarded B rules can contribute executable conclusions.
"""
import os
import re
from hashlib import sha256
from cpu_llm.semantic_atoms import negate

FLAG = "CPU_LLM_CONTEXTUAL_LOGIC_BINDING"
SCHEMA = "sun-contextual-logic-binding-v1"
_PREFIX = "@request:family:"
# Singular descriptions only. Neither parenthood nor legal status is inferred.
_KIN = r"(?:mother|father)"
_SUBJECT = re.compile(r"^(?P<ref>my "+_KIN+r")\s+", re.I)
_QUESTION = re.compile(r"^(?:is|does|do|can|may|must|should|could|will|would)\s+(?P<ref>my "+_KIN+r")\s+", re.I)
_MENTION = re.compile(r"\bmy\s+"+_KIN+r"\b", re.I)
_PLACEHOLDER = "the contextual referent"
_PERSON_PREFIX = "@request:person:"
from cpu_llm.sun_source_structure import _NAME,enabled as structure_enabled
_NAMED_SUBJECT=re.compile("^"+_NAME.pattern+r"\s+")
_NAMED_QUESTION=re.compile(r"^(?i:is|does|do|can|may|must|should|could|will|would)\s+"+_NAME.pattern+r"\s+")



def enabled():
    return (os.getenv(FLAG) == "1" and os.getenv("CPU_LLM_SEMANTIC_NODE") == "1"
            and os.getenv("CPU_LLM_LOGICAL_COMPILER") == "1")


def family_id(atom):
    return bool(atom and isinstance(atom[0], str) and atom[0].startswith((_PREFIX,_PERSON_PREFIX)))


def _reference(text, match):
    a,b=match.span("ref")
    return dict(start=a,end=b,text=text[a:b])


def _compile(text, match, compiler, nlp, *, question,named=False):
    """Replace only the exact subject span, then replay the complete clause.

    The synthetic subject is never a B entity or source fact. Keep it out of
    the user input and verify no object/role contains the placeholder.
    """
    a,b=match.span("ref")
    if _PLACEHOLDER in text.casefold() or len(list((_NAME if named else _MENTION).finditer(text))) != 1:
        return None
    canonical=text[:a]+_PLACEHOLDER+text[b:]
    detail={}
    atom=compiler(canonical,nlp,question=question,request=True,detail=detail)
    if not atom or atom[0]!="contextual referent" or "contextual referent" in atom[2]:
        return None
    key=(_PERSON_PREFIX+match["relationship"].casefold()+":"+sha256(match["name"].encode()).hexdigest() if named else _PREFIX+match["ref"].casefold().split()[-1])
    return (key,*atom[1:])


def compile_reference(question, scenario, segments, compiler, nlp):
    """Construct exact A reference and assumptions, or abstain.

    All scenario clauses must be independently compilable; the named family
    subject must have an explicit positive class assertion in A. No source
    text, retrieval score, pronoun, or name guesses determine its identity.
    """
    if not enabled() or not scenario or len(question)>500 or len(scenario)>8000:
        return None
    named=structure_enabled() and _NAMED_QUESTION.match(question) is not None
    qmatch=(_NAMED_QUESTION if named else _QUESTION).match(question)
    if not qmatch or _PLACEHOLDER in scenario.casefold():
        return None
    goal=_compile(question,qmatch,compiler,nlp,question=True,named=named)
    if goal is None:
        return None
    clauses=[];witnesses=[];type_witnesses=[]
    for start,end,quote in segments:
        if scenario[start:end]!=quote:return None
        match=(_NAMED_SUBJECT if named else _SUBJECT).match(quote)
        detail={}
        if match:
            atom=_compile(quote,match,compiler,nlp,question=False,named=named)
            if not atom or atom[0]!=goal[0]:return None
            # Initial scenario grammar does not interpret event intention or
            # broad relational descriptions as family-identity assertions.
            permitted={"is_a","has_state"}
            if os.getenv("CPU_LLM_SUN_BLUEPRINT")=="1":
                from cpu_llm.semantic_blueprint import enabled as blueprint_enabled
                if blueprint_enabled():permitted.add("lives_in")
            if atom[1] not in permitted or atom[4]!="asserted":return None
            ref=_reference(quote,match)
            witness=dict(start=start+ref["start"],end=start+ref["end"],text=ref["text"])
            witnesses.append(witness)
            if atom[1]=="is_a" and not atom[3]:
                type_witnesses.append(dict(atom=atom,start=start,end=end,text=quote))
            detail["reason"]="compiled_local_named_subject" if named else "compiled_local_family_subject"
        else:
            if _MENTION.search(quote) or (named and _NAME.search(quote)):return None
            atom=compiler(quote,nlp,request=True,detail=detail)
            if atom is None:return None
        clauses.append(dict(atom=atom,text=quote,start=start,end=end,
                            status="user_supplied_assumption",diagnostic=detail))
    if not type_witnesses:return None
    if named and len({x["atom"][2] for x in type_witnesses})!=1:return None
    if any(negate(c["atom"]) in {x["atom"] for x in clauses} for c in type_witnesses):
        return None
    ref=dict(schema=SCHEMA,kind="explicit_named_subject" if named else "explicit_family_subject",query_span=_reference(question,qmatch),
             antecedents=witnesses,type_witnesses=type_witnesses,atom=goal,
             status="request_local_binding",reasoning_admission=False,index_write=False)
    return dict(goal=goal,clauses=clauses,reference=ref)


def source_role_bindings(goal, assumptions, groups):
    """Select exact B role witnesses after full source-rule replay.

    A type membership is a scenario assumption, never a B fact. All source
    rules remain in the verifier's groups (including competing/negative heads).
    A witness is a necessary handoff condition, not an entailment.
    """
    types={a["atom"][2]:a for a in assumptions
           if a["atom"][0]==goal[0] and a["atom"][1]=="is_a"
           and not a["atom"][3] and a["atom"][4]=="asserted"}
    matches=[]
    for key in sorted(groups):
        for r in groups[key]:
            if r["head"] not in (goal,negate(goal)):continue
            for p in r["premises"]:
                if p==(goal[0],"is_a",p[2],False,"asserted") and p[2] in types:
                    a=types[p[2]]
                    matches.append(dict(source=r["source"],source_scope=key,
                        role_atom=list(p),query_goal=list(goal),type_assumption=dict(
                            start=a["start"],end=a["end"],text=a["text"],atom=list(a["atom"])),
                        status="source_rule_role_match",reasoning_admission=False))
                    if len(matches)>=8:return matches
    return matches


def search_targets(goal, assumptions):
    """Use only the explicit A role and goal values for the existing hop queue."""
    if not family_id(goal):return []
    predicate=goal[1]
    if predicate.startswith("event:"):
        predicate=predicate.split(":")[1]
    if predicate=="has_state":predicate=""
    words=[predicate,goal[2]]
    targets=[]
    for a in assumptions:
        atom=a.get("atom")
        if not atom or atom[0]!=goal[0] or atom[1]!="is_a" or atom[3] or atom[4]!="asserted":continue
        parts=[atom[2],*words]
        if all(not p or re.fullmatch(r"[a-z0-9][a-z0-9 _-]{0,119}",p) for p in parts):
            query=" ".join(p.replace("_"," ") for p in parts if p)
            target=dict(kind="contextual_role_binding",query=query,reasoning_admission=False)
            if target not in targets:targets.append(target)
        if len(targets)>=2:break
    return targets

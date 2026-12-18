"""Reviewed, deliberately bounded ground-clause grammar.

This is not an open-domain parser. Atom identity preserves modifier, polarity,
direction, modality and literal scope. No pronoun, quantifier or similarity
substitution. Source and scenario can share the same grammar but not trust.
"""
import re

GRAMMAR = "ground-clause-v1"
VERBS = {
    "causes": ("cause","causes"), "enables": ("enable","enables"),
    "prevents": ("prevent","prevents"), "requires": ("require","requires"),
    "depends_on": ("depend on","depends on"), "reduces": ("reduce","reduces"),
    "increases": ("increase","increases"), "constrains": ("constrain","constrains"),
    "permits": ("permit","permits"), "prohibits": ("prohibit","prohibits"),
    "precedes": ("precede","precedes"), "follows": ("follow","follows"),
    "supports": ("support","supports"), "contradicts": ("contradict","contradicts"),
    "excludes": ("exclude","excludes"), "overrides": ("override","overrides"),
    "applies_to": ("apply to","applies to"),
}
MODALS = {"can","may","must","should","could","might"}
_BLOCK = set("i me my mine you your yours he she his her it its they them their we us our this that these those each every all any some no neither either both and or if unless not never is are was were be been being has have had do does did can may must should could might will would shall only except when where which who because therefore but although normally generally usually sometimes always reportedly allegedly according claimed said says than".split())
# No free-form endpoint interpretation; numbers and lexical modifiers survive.
_WORD = r"[A-Za-z0-9][A-Za-z0-9-]*"


def norm(value):
    return " ".join(value.casefold().split())


def entity(value, *, noun_lexemes=()):
    """Normalize a ground endpoint.

    Only the role-checked dependency compiler may supply noun_lexemes. A
    known relation surface can also be a noun (e.g. a permit); the old
    string-only grammar still rejects it because it cannot disambiguate.
    Scope/reserved pronouns and all other lexical checks remain unchanged.
    """
    value=norm(value)
    value=re.sub(r"^the ","",value)
    words=value.split()
    if not 1<=len(words)<=6 or words[0] in {"a","an"}:
        return None
    reserved={w for pair in VERBS.values() for verb in pair for w in verb.split() if w not in {"on","to"}}
    licensed={norm(w) for w in noun_lexemes}
    if any(w in _BLOCK or (w in reserved and w not in licensed) or not re.fullmatch(_WORD,w) for w in words):
        return None
    return value


def negate(atom):
    return (*atom[:3],not atom[3],atom[4])


def atom(subject,predicate,obj,negative=False,modality="asserted"):
    a,b=entity(subject),entity(obj)
    if a is None or b is None:
        return None
    return (a,predicate,b,bool(negative),modality)


def _parsed(subject,predicate,obj,negative=False,modality="asserted",surface=""):
    a=atom(subject,predicate,obj,negative,modality)
    return dict(atom=a,subject=subject,predicate=predicate,object=obj,polarity="negative" if negative else "positive",
                modality=modality,predicate_surface=surface) if a is not None else None


def parse_atom(text):
    text=text.strip()
    if not text or len(text)>300 or re.search(r"[^A-Za-z0-9 -]",text):
        return None
    # Ground relational verbs: do/does not uses the base form, positive
    # simple present accepts either form. Modal surfaces remain distinct.
    for predicate,(base,present) in VERBS.items():
        pattern=rf"(?P<s>.+?)\s+(?:(?P<m>can|may|must|should|could|might|do|does)\s+)?(?:(?P<n>not)\s+)?(?P<v>{re.escape(present)}|{re.escape(base)})\s+(?P<o>.+)"
        m=re.fullmatch(pattern,text,re.I)
        if not m:
            continue
        modal=norm(m["m"] or "")
        if (modal and norm(m["v"])!=base) or (modal in {"do","does"} and not m["n"]) or (m["n"] and not modal):
            continue
        if not modal and norm(m["v"])==base:
            # Base forms with bare plural subjects are not ground entities.
            # Only the controlled definite subject form is permitted.
            if not norm(m["s"]).startswith("the "):
                continue
        return _parsed(m["s"],predicate,m["o"],bool(m["n"]),modal if modal in MODALS else "asserted",m["v"])
    m=re.fullmatch(r"(?P<s>.+?)\s+(?P<v>is|are)\s+(?:(?P<n>not)\s+)?(?P<o>.+)",text,re.I)
    if not m:
        return None
    obj=m["o"]
    for prefix,predicate in (("greater than ","greater_than"),("part of ","part_of"),("inside ","located_in"),("in ","located_in"),("a ","is_a"),("an ","is_a")):
        if norm(obj).startswith(prefix):
            return _parsed(m["s"],predicate,obj[len(prefix):],bool(m["n"]),surface=m["v"]+" "+prefix.strip())
    # Single state token; preserve its polarity explicitly.
    if re.fullmatch(_WORD,obj):
        return _parsed(m["s"],"has_state",obj,bool(m["n"]),surface=m["v"])
    return None


def parse_clause(quote):
    """Compile explicit ground single-statement grammar or return None.
    Output is data, never trusted executable code.
    """
    if not isinstance(quote,str) or not quote.endswith(".") or len(quote)>1000:
        return None
    body=quote[:-1].strip()
    if re.search(r"[.!?;:\n]",body):
        return None
    lead=re.fullmatch(r"If (.+?), (.+)",body,re.I)
    if lead:
        condition,main=lead.groups()
        marker="if"
    else:
        trail=re.fullmatch(r"(.+?)\s+(only if|if|unless|except when)\s+(.+)",body,re.I)
        if trail:
            main,marker,condition=trail.groups()
            marker=norm(marker)
        else:
            main,marker,condition=body,None,None
    root=parse_atom(main)
    if not root or root["modality"]!="asserted":
        return None  # modal scope is not a classical positive/negative literal
    conditions=[]
    if marker:
        for part in re.split(r"\s+and\s+",condition,flags=re.I):
            value=parse_atom(part)
            if value is None or value["modality"]!="asserted":
                return None
            conditions.append(value["atom"])
        if not 1<=len(conditions)<=4:
            return None
    head=root["atom"]
    premises=conditions
    exceptions=[]
    if marker=="only if":
        if len(conditions)!=1:
            return None
        head,premises=conditions[0],[head]
    elif marker in {"unless","except when"}:
        if len(conditions)!=1:
            return None
        exceptions=conditions
        premises=[negate(conditions[0])]
    return dict(grammar=GRAMMAR,root=root,head=head,premises=premises,exceptions=exceptions,
                marker=marker)


def parse_goal(question):
    if not isinstance(question,str) or not question.strip().endswith("?"):
        return None
    body=question.strip()[:-1].strip()
    m=re.fullmatch(r"(Does|Do|Can|May|Must|Should|Could|Might) (.+)",body,re.I)
    if m:
        aux=norm(m[1])
        for _,(base,present) in VERBS.items():
            r=re.fullmatch(rf"(.+?)\s+{re.escape(base)}\s+(.+)",m[2],re.I)
            if r:
                statement=f"{r[1]} {present} {r[2]}" if aux in {"does","do"} else f"{r[1]} {aux} {base} {r[2]}"
                a=parse_atom(statement)
                return a["atom"] if a else None
        return None
    m=re.fullmatch(r"(Is|Are) (.+)",body,re.I)
    if m:
        # Split at a controlled complement marker, otherwise the final state
        # token. Reject ambiguity rather than guessing an antecedent.
        r=re.fullmatch(r"(.+?)\s+(greater than .+|part of .+|inside .+|in .+|an? .+)",m[2],re.I)
        if not r:
            r=re.fullmatch(r"(.+)\s+("+_WORD+r")",m[2],re.I)
        if r:
            a=parse_atom(f"{r[1]} {m[1]} {r[2]}")
            return a["atom"] if a else None
    return None


def scenario_atoms(text):
    """All scenario clauses must parse. Do not ignore a hidden contradiction."""
    if not isinstance(text,str) or len(text)>8000:
        return None
    clauses=[s.strip() for s in re.split(r"[.\n]",text) if s.strip()]
    if not 1<=len(clauses)<=32:
        return None
    out=[]
    for clause in clauses:
        parsed=parse_atom(clause)
        if not parsed or parsed["modality"]!="asserted":
            return None
        out.append(dict(atom=parsed["atom"],text=clause,status="user_supplied_assumption"))
    return out


def goal_for_claim(subject,predicate,obj):
    """Controlled explicit claim adapter; no guessed question or pronoun."""
    if not isinstance(subject,str) or not isinstance(obj,str):
        return None
    if not entity(subject) or not entity(obj):
        return None
    if predicate in VERBS:
        return f"Does {subject} {VERBS[predicate][0]} {obj}?"
    prefixes={"has_state":"","is_a":"a ","part_of":"part of ","located_in":"inside ","greater_than":"greater than "}
    if predicate in prefixes:
        return f"Is {subject} {prefixes[predicate]}{obj}?"
    return None

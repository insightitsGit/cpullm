"""Shared bounded modal/scope representation for ingestion and SUN.

Ordered operators are observations of explicit language, not modal truths.
Only role-complete actions with explicit actors may enter the exact atom gate.
"""
import os
import re
from hashlib import sha256

SCHEMA="sun-compositional-ir-v1"
FLAG="CPU_LLM_COMPOSITIONAL_COMPILER"
# Longest explicit surfaces first. No claim that future means legal obligation.
FORMS={
    "will not have to":("future","not","necessity"),
    "will not need to":("future","not","necessity"),
    "will have to":("future","necessity"),
    "will need to":("future","necessity"),
    "may have to":("possible","necessity"),
    "might have to":("possible","necessity"),
    "may need to":("possible","necessity"),
    "might need to":("possible","necessity"),
    "does not have to":("not","necessity"),
    "do not have to":("not","necessity"),
    "does not need to":("not","necessity"),
    "do not need to":("not","necessity"),
    "is not required to":("not","necessity"),
    "are not required to":("not","necessity"),
    "is required to":("necessity",),
    "are required to":("necessity",),
    "must not":("necessity","not"),
    "must":("necessity",),
    "has to":("necessity",),
    "have to":("necessity",),
    "needs to":("necessity",),
    "need to":("necessity",),
    "will not":("future","not"),
    "will":("future",),
}
_ALT="|".join(re.escape(v) for v in sorted(FORMS,key=lambda x:(-len(x),x)))
_STATEMENT=re.compile(r"^(?P<subject>.+?)\s+(?P<modal>"+_ALT+r")\s+(?P<action>.+)$",re.I)
_INTENT_FORMS={"would like to":("desire",),"want to":("desire",),"wants to":("desire",),
               "intend to":("intention",),"intends to":("intention",),"plan to":("intention",),"plans to":("intention",)}
_INTENT=re.compile(r"^(?P<subject>.+?)\s+(?P<modal>"+"|".join(_INTENT_FORMS)+r")\s+(?P<action>.+)$",re.I)
_QUESTION=re.compile(r"^(?P<prefix>will|does|do|is|are|am)\s+(?P<subject>.+?)\s+(?P<tail>not have to|not need to|have to|need to|not required to|required to)\s+(?P<action>.+)\?$",re.I)
_SCOPE=re.compile(r"\b(?:only if|except when|if|when|unless|except|before|after|while|until|and|or)\b",re.I)
_POSSESSIVE=re.compile(r"\b(?:my|our|your|his|her|their|its)\s+[\w-]+(?:\s+[\w-]+){0,2}",re.I)


def enabled():
    return os.getenv(FLAG)=="1"


def parse_modal_surface(text,*,question=False):
    """Recognize explicit operator stacks; no lexical or role guesses."""
    if not isinstance(text,str) or len(text)>1000 or re.search(r'[;:"“”\n]',text):
        return None
    if question:
        m=_QUESTION.fullmatch(text)
        if not m:
            from cpu_llm.logical_compiler import relation_compiler_enabled
            explicit=re.fullmatch(r"(?P<prefix>must)\s+(?P<subject>I|we)\s+(?P<action>.+)\?",text,re.I) if relation_compiler_enabled() else None
            if explicit:
                return dict(subject=explicit["subject"],action=explicit["action"],operators=["necessity"],surface=explicit["prefix"],
                            subject_span=list(explicit.span("subject")),action_span=list(explicit.span("action")),
                            modal_spans=[list(explicit.span("prefix"))],reasoning_admission=False)
            # Explicit request-local subject; a general noun phrase needs the
            # dependency parser rather than a guessed subject boundary.
            bare=re.fullmatch(r"(?P<prefix>will)\s+(?P<subject>I|we)\s+(?P<action>.+)\?",text,re.I)
            if not bare:return None
            return dict(subject=bare["subject"],action=bare["action"],operators=["future"],surface=bare["prefix"],
                        subject_span=list(bare.span("subject")),action_span=list(bare.span("action")),
                        modal_spans=[list(bare.span("prefix"))],reasoning_admission=False)
        prefix,tail=m["prefix"].casefold(),m["tail"].casefold()
        if prefix=="will" and tail in {"need to","have to","not need to","not have to"}:
            ops=FORMS["will "+tail]
        elif prefix in {"do","does"} and tail in {"need to","have to","not need to","not have to"}:
            ops=("not","necessity") if tail.startswith("not ") else ("necessity",)
        elif prefix in {"is","are","am"} and tail in {"required to","not required to"}:
            ops=("not","necessity") if tail.startswith("not ") else ("necessity",)
        else:return None
        modal_spans=[list(m.span("prefix")),list(m.span("tail"))]
        surface=m["prefix"]+" "+m["tail"]
    else:
        body=text.rstrip(".!").rstrip()
        m=_STATEMENT.fullmatch(body)
        from cpu_llm.sun_source_structure import enabled as structural_enabled
        if not m and structural_enabled():m=_INTENT.fullmatch(body)
        if not m:return None
        surface_key=m["modal"].casefold()
        ops=FORMS.get(surface_key) or _INTENT_FORMS[surface_key]
        modal_spans=[list(m.span("modal"))]
        surface=m["modal"]
    return dict(subject=m["subject"],action=m["action"],operators=list(ops),surface=surface,
                subject_span=list(m.span("subject")),action_span=list(m.span("action")),modal_spans=modal_spans,
                reasoning_admission=False)


def atom_mode(ops):
    """Only the outer NOT maps to the existing atom polarity bit."""
    negative=bool(ops and ops[0]=="not")
    rest=ops[1:] if negative else ops
    return "compositional:v1:"+":".join(rest),negative


def inspect_composition(text,frames=()):
    """Exact source/request annotations for downstream interpretation; no facts."""
    modals=[]; scopes=[]; references=[]; directions=[]
    for m in _SCOPE.finditer(text):
        scopes.append(dict(marker=m[0].casefold(),start=m.start(),end=m.end(),text=m[0]))
        if len(scopes)==32:break
    for m in _POSSESSIVE.finditer(text):
        references.append(dict(kind="possessive_candidate",start=m.start(),end=m.end(),text=m[0],
                               reasoning_admission=False))
        if len(references)==16:break
    for m in re.finditer(r"[^\n.!?]+(?:[.!?]+|$|(?=\n))",text):
        part=m[0].strip();offset=m.start()+len(m[0])-len(m[0].lstrip())
        parsed=parse_modal_surface(part,question=part.endswith("?"))
        if parsed:
            modals.append(dict(parsed,offset=offset,end=offset+len(part),text=part))
        if len(modals)==16:break
    # Keep parser-observed endpoints on their own predicate; don't infer a
    # route from two unrelated verbs or identify geography by word similarity.
    for frame in frames:
        if frame.get("representation")!="dependency_candidate":continue
        a,b=frame.get("predicate_start"),frame.get("predicate_end")
        if type(a) is not int or type(b) is not int or not 0<=a<b<=len(text):continue
        endpoints=[]
        for r in frame.get("roles",[]):
            x,y=r.get("start"),r.get("end")
            if r.get("role") not in {"prep:from","prep:to","prep:into","prep:out","prep:in"}:continue
            if type(x) is int and type(y) is int and 0<=x<y<=len(text) and text[x:y]==r.get("text"):
                endpoints.append(dict(role=r["role"],start=x,end=y,text=text[x:y]))
        if endpoints:
            directions.append(dict(predicate=text[a:b],predicate_span=[a,b],endpoints=endpoints,reasoning_admission=False))
        if len(directions)==16:break
    return dict(schema=SCHEMA,text_sha256=sha256(text.encode()).hexdigest(),modals=modals,
                scopes=scopes,references=references,directions=directions,reasoning_admission=False)


def node_plan(ir,language,*,get_node=None):
    """Route only typed observations; never invent possible worlds or intervals."""
    from cpu_llm.reasoning.registry import available,get
    names=available()
    get_node=get if get_node is None else get_node
    needs={"modal":"explicit accessible world truth values","temporal":"explicit event intervals or complete truth trace",
           "spatial":"explicit region sets; direction is not region overlap",
           "nonmonotonic":"validated prerequisite and exception facts","deductive":"admitted source rules and goal",
           "causal":"explicit directed source-supported edges","counterfactual":"validated intervention model",
           "analogical":"role-aligned independent source domains","inductive":"representative repeated observations",
           "abductive":"competing hypotheses with justified explanatory coverage",
           "argumentation":"validated competing claims and attack edges",
           "fuzzy":"defined membership functions","probabilistic":"calibrated probability model",
           "rough_set":"defined universe and equivalence relation","evidential":"justified evidence mass assignments",
           "case_based":"comparable prior cases with outcomes",
           "possibilistic":"grounded possibility distribution"}
    # A syntactic coverage diagnostic uses the composition node's boolean
    # contract; its output means coverage, not truth or proof.
    leaves=language.get("leaves",[])
    used=[]
    if leaves:
        try:
            result=get_node("compositional").decide(parts=[1.0 if l.get("atom") else 0.0 for l in leaves],operator="and")
            used.append(dict(node="compositional",status="applied",basis="compiled leaf coverage, not truth",reading=result.public()))
        except Exception as error:
            used.append(dict(node="compositional",status="unavailable",error_kind=type(error).__name__))
    return dict(registry=names,readings=used,deferred=[dict(node=n,required=why) for n,why in needs.items() if n in names],
                promotion="blocked",reasoning_admission=False)

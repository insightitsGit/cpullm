"""Explicit counted cross-chunk all-list composition. No adjacency-only proof.

A group is created at ingestion and attached to every member. Replay requires
the same exact current chunks and all matching persisted receipts. The count
is a completeness witness, not a guess from a missing next paragraph.
"""
import os
import re
from hashlib import sha256
from cpu_llm.semantic_blueprint import enabled as blueprint_enabled,digest
from cpu_llm.sun_source_structure import enabled as structure_enabled,compile_list

FLAG="CPU_LLM_SUN_BLUEPRINT_COMPOSITION"
SCHEMA="sun-counted-source-group-v1"
_HEADER=re.compile(r"(?P<subject>(?:Every|The) [A-Za-z][A-Za-z -]{0,80}) must do all of the following (?P<count>two|three|four|2|3|4) (?:things|actions):",re.I)
_ID=re.compile(r"(.+-p)([0-9]{4,})")
_ITEM=re.compile(r"[-*] [^\n\r]+")


def enabled():
    return os.getenv(FLAG)=="1" and blueprint_enabled() and structure_enabled()


def count_header(text):
    m=_HEADER.fullmatch(text.strip())
    if not m:return None
    return {"two":2,"three":3,"four":4,"2":2,"3":3,"4":4}[m["count"].casefold()]


def neighbor(doc,offset):
    m=_ID.fullmatch(doc)
    if not m or int(m[2])+offset<1:return None
    return m[1]+str(int(m[2])+offset).zfill(len(m[2]))


def _span(doc,text):
    a=len(text)-len(text.lstrip());b=len(text.rstrip())
    return dict(document_id=doc,start=a,end=b,quote=text[a:b],source_sha256=sha256(text.encode()).hexdigest())


def make_group(anchor,texts):
    """Return a receipt only for one full, explicit counted list."""
    text=texts.get(anchor)
    count=count_header(text) if isinstance(text,str) else None
    if count is None or not neighbor(anchor,0):return None
    docs=[neighbor(anchor,i) for i in range(count+1)]
    if any(d not in texts or not isinstance(texts[d],str) for d in docs):return None
    spans=[_span(d,texts[d]) for d in docs]
    items=[s["quote"] for s in spans[1:]]
    if any(not _ITEM.fullmatch(item) for item in items):return None
    if any(item[0]!=items[0][0] for item in items):return None
    # A terminal period only at the explicit last item. No entire sentences,
    # multiple lines, dangling clauses or punctuation repair.
    if not items[-1].endswith(".") or any(item.endswith((".", "!", "?")) for item in items[:-1]):return None
    if sum(len(s["quote"]) for s in spans)+count>1000:return None
    # If another marked item is already in the batch/snapshot, the declared
    # count contradicts the observed structure. Don't accept partial lists.
    following=texts.get(neighbor(anchor,count+1))
    if isinstance(following,str) and _ITEM.fullmatch(following.strip()):return None
    result=dict(schema=SCHEMA,anchor_id=anchor,count=count,spans=spans,
                authority="explicit_count_and_markers",reasoning_admission=False)
    result["group_sha256"]=digest(result)
    return result


def discover(chunks):
    texts=dict(chunks)
    if len(texts)!=len(chunks):return {}
    output={}
    for doc,text in chunks:
        if not count_header(text):continue
        group=make_group(doc,texts)
        if group and not any(s["document_id"] in output for s in group["spans"]):
            for s in group["spans"]:output[s["document_id"]]=group
    return output


def checked_group(group,texts):
    if not enabled() or not isinstance(group,dict):return None
    anchor=group.get("anchor_id")
    if not isinstance(anchor,str):return None
    expected=make_group(anchor,texts)
    return expected if expected is not None and expected==group else None


def checked_source(source,texts):
    """Validate anchor and all exact original source references."""
    if not isinstance(source,dict):return None
    group=checked_group(source.get("structural_group"),texts)
    if not group:return None
    if any(source.get(k)!=v for k,v in group["spans"][0].items()):return None
    return group


def replay(group,texts,nlp=None,detail=None):
    group=checked_group(group,texts)
    if not group:return []
    from cpu_llm.logical_compiler import compile_rule
    header=_HEADER.fullmatch(group["spans"][0]["quote"])
    # Only the verified explicit count is removed from the internal compiler
    # scaffold. Evidence remains the original ordered spans, not this string.
    quote=header["subject"]+" must do all of the following:\n"+"\n".join(s["quote"] for s in group["spans"][1:])
    return compile_list(quote,compile_rule,nlp,detail)


def admitted_groups(texts,stored,nlp=None):
    """Check independent per-chunk receipts before consuming a group."""
    from cpu_llm.logical_compiler import source_compilation
    by_doc={}
    for g in stored:
        doc=g.get("document_id")
        if doc in by_doc:return {}
        by_doc[doc]=g
    output={}
    for doc in sorted(texts):
        g=by_doc.get(doc) or {}
        group=g.get("structural_group")
        if not group or group.get("anchor_id")!=doc:continue
        valid=checked_group(group,texts)
        if not valid:continue
        for ref in valid["spans"]:
            d=ref["document_id"];graph=by_doc.get(d) or {}
            if graph.get("structural_group")!=valid or graph.get("source_sha256")!=ref["source_sha256"]:break
            current=source_compilation(texts[d],nlp)
            if current!=graph.get("logical_compilation") or current["rules"] or current["budget_exhausted"]:break
        else:
            rules=replay(valid,texts,nlp)
            if rules and not any(s["document_id"] in output for s in valid["spans"]):
                for s in valid["spans"]:output[s["document_id"]]=(valid,rules)
    return output


def shared_subject_conjunction(quote,nlp,compiler,*,request=False):
    """Explicit subject with 2–4 independently complete positive predicates.

    No distributed scope, implicit copula, OR, modal, negation or guessed
    antecedent. Each leaf retains the entire original sentence plus the
    precise explicit subject and predicate spans. All or nothing.
    """
    if not enabled() or len(quote)>500 or not quote.endswith("."):return []
    if re.search(r'[!?;:,"“”@\n]|\b(?:or|either|neither|not|never|if|unless|except|only|because|while|when|before|after|until|may|might|can|could|must|should|will|would)\b',quote,re.I):return []
    body=quote[:-1]
    joins=list(re.finditer(r"\s+and\s+",body,re.I))
    if not 1<=len(joins)<=3:return []
    bounds=[(0,joins[0].start()),*[(a.end(),b.start()) for a,b in zip(joins,joins[1:])],(joins[-1].end(),len(body))]
    first=body[:bounds[0][1]]
    atom=compiler(first,nlp,request=request)
    if not atom or atom[3] or atom[4]!="asserted":return []
    if request and atom[0] in {"@request:individual","@request:group"}:
        subject="I" if atom[0]=="@request:individual" else "we"
    elif re.fullmatch(r"[a-z0-9-]+(?: [a-z0-9-]+){0,5}",atom[0]):
        subject="the "+atom[0]
    else:return []
    m=re.match(r"\s+".join(map(re.escape,subject.split()))+r"\s+",first,re.I)
    if not m:return []
    subject_end=m.end()
    while subject_end and first[subject_end-1].isspace():subject_end-=1
    actual=first[:subject_end]
    from cpu_llm.semantic_atoms import VERBS
    predicates={"is","are","am","has","have","lives","live","resides","reside","dwells","dwell"}
    predicates.update(s for pair in VERBS.values() for s in pair)
    allowed=re.compile("^(?:"+"|".join(re.escape(v) for v in sorted(predicates,key=lambda v:(-len(v),v)))+r")\s+",re.I)
    if not allowed.match(first[m.end():]):return []
    results=[]
    for i,(a,b) in enumerate(bounds):
        start=m.end() if i==0 else a
        phrase=body[start:b]
        if not allowed.match(phrase):return []
        parsed=atom if i==0 else compiler(actual+" "+phrase,nlp,request=request)
        if not parsed or parsed[0]!=atom[0] or parsed[3] or parsed[4]!="asserted" or parsed in [r["atom"] for r in results]:return []
        results.append(dict(atom=parsed,start=0,end=len(quote),text=quote,
            diagnostic=dict(reason="compiled_shared_subject_predicate",subject_span=[0,subject_end],predicate_span=[start,b])))
    return results

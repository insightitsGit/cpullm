"""Bounded structural observations; adjacency is never a proof."""
import os
import re
from hashlib import sha256

FLAG="CPU_LLM_SUN_STRUCTURAL_COMPILER"
_ID=re.compile(r"(.+-p)([0-9]{4,})")
_LIST=re.compile(r"^(?P<subject>(?:Every|The) [^\n:]{1,100}) must do all of the following:",re.I)
_ITEM=re.compile(r"(?P<marker>[-*]) (?P<action>[^\n]+)")
_NAME=re.compile(r"\b(?P<ref>(?i:my (?P<relationship>friend|mother|father|brother|sister)) (?P<name>[A-Z][a-zA-Z-]{1,39}))\b")
_PRONOUN=re.compile(r"\b(?:he|she|him|her|his|hers|they|them|their)\b",re.I)


def enabled():
    return os.getenv(FLAG)=="1" and os.getenv("CPU_LLM_LOGICAL_COMPILER")=="1"


def digest(text):
    return sha256(text.encode()).hexdigest()


def kind(text):
    text=text.strip()
    if text.endswith(":"):return "colon_introducer"
    if _ITEM.fullmatch(text):return "marked_item"
    if text and not text.endswith((".", "!", "?")):return "unfinished_fragment"
    return "ordinary"


def previous(doc):
    m=_ID.fullmatch(doc)
    if not m or int(m[2])==0:return None
    return m[1]+str(int(m[2])-1).zfill(len(m[2]))


def observation(doc,text,current):
    result=dict(kind=kind(text),source_sha256=digest(text),reasoning_admission=False)
    if result["kind"] not in {"marked_item","unfinished_fragment"}:return result
    parent=previous(doc)
    # A single exact predecessor is the only initial lineage candidate.
    if parent in current and kind(current[parent])=="colon_introducer":
        result["candidate_parent"]=dict(document_id=parent,source_sha256=digest(current[parent]))
    return result


def identity_observations(question,scenario):
    result=[]
    for origin,text in (("question",question),("scenario",scenario)):
        for m in _NAME.finditer(text[:8000]):
            result.append(dict(origin=origin,kind="named_possessive_witness",start=m.start(),end=m.end(),
                text=m[0],name=m["name"],relationship=m["relationship"].casefold(),reasoning_admission=False))
        for m in _PRONOUN.finditer(text[:8000]):
            result.append(dict(origin=origin,kind="unresolved_pronoun",start=m.start(),end=m.end(),
                text=m[0],reasoning_admission=False))
    return result[:32]


def list_candidate(text):
    return bool(_LIST.match(text.strip()))


def compile_list(quote,compiler,nlp,detail):
    """An explicit all-list is admitted atomically, with full original replay."""
    def fail(reason):
        if detail is not None:detail["reason"]=reason
        return []
    if len(quote)>1000 or not quote.endswith("."):return fail("source_list_boundary_or_budget")
    m=_LIST.match(quote)
    if not m or not quote[m.end():].startswith("\n"):return fail("source_list_format")
    lines=quote[m.end()+1:].split("\n")
    if not 2<=len(lines)<=4:return fail("source_list_item_budget")
    subject=m["subject"]
    if not re.fullmatch(r"(?:Every|The) [a-zA-Z][a-zA-Z -]{0,80}",subject,re.I) or re.search(r"\b(?:and|or|not|any|only|except|if|unless)\b",subject,re.I):
        return fail("source_list_subject")
    rules=[];marker=None
    for line in lines:
        item=_ITEM.fullmatch(line)
        if not item or (marker and marker!=item["marker"]):return fail("source_list_item_format")
        marker=item["marker"];action=item["action"].removesuffix(".")
        if re.search(r'[.!?;:,"“”@]|\b(?:and|or|not|never|any|only|except|if|unless|when|before|after|while|until)\b',action,re.I):
            return fail("source_list_ambiguous_item")
        d={};r=compiler(subject+" must "+action+".",nlp,detail=d)
        if not r or r["head"][4]!="compositional:v1:necessity" or r["head"][3] or (subject.casefold().startswith("every ") and not r["variable"]):
            return fail("source_list_uncompiled_item:"+d.get("reason","unknown"))
        if r in rules:return fail("source_list_duplicate_item")
        rules.append(r)
    if detail is not None:detail.update(reason="compiled_explicit_all_list",leaves=len(rules))
    return rules

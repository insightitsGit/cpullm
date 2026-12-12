"""Explicit embedded passive clauses only; abstain on ambiguity."""
import hashlib,re
from cpu_llm.predicate_verify import ENTITY,UNSAFE
FORMS={"directed":"directed","authored":"written","produced":"produced","founded":"founded"}
def verify_clause(candidate,rows):
    src=candidate["source"]
    matches=[r["chunk_text"] for r in rows if r["document_id"]==src["document_id"]]
    if len(matches)!=1:return False
    body=matches[0]; a,b=src["start"],src["end"]
    if not 0<=a<b<=len(body) or body[a:b]!=src["text"] or hashlib.sha256(body.encode()).hexdigest()!=src["sha256"]:return False
    s,o=candidate["subject"],candidate["object"]
    verb=FORMS.get(candidate["relation"])
    if not verb or candidate.get("polarity")=="negative" or not ENTITY.fullmatch(s) or not ENTITY.fullmatch(o):return False
    # Restrict to explicit title + copular film/book description, with no negation or modality.
    text=body.strip()
    if text!=src["text"].strip() or re.search(r'\b(?:not|never|if|unless|may|might|could|would|allegedly|reportedly|planned|proposed|fictional|claimed|said|without)\b',text,re.I):return False
    if UNSAFE.search(s+" "+o):return False
    pattern=rf'{re.escape(o)} is (?:a|an|the) (?:[\w-]+ ){{0,12}}(?:film|movie|book|novel) (?:directed by {ENTITY.pattern} and |written by {ENTITY.pattern} and )?{verb} by {re.escape(s)}(?: and (?:written|directed|produced) by {ENTITY.pattern})?\.'
    return re.fullmatch(pattern,text) is not None

"""Conservative independent surface grammar check; no world-truth assertion."""
import hashlib
import re

FORMS={"authored":("wrote","was written by"),"founded":("founded","was founded by"),
       "directed":("directed","was directed by"),"produced":("produced","was produced by")}
ENTITY=re.compile(r"[A-Z][A-Za-z'-]*(?: [A-Z][A-Za-z'-]*){0,5}")
UNSAFE=re.compile(r"\b(?:he|she|it|they|we|you|i|this|that|not|never|if|unless|may|might|could|would|and|or|allegedly|reportedly)\b",re.I)

def verify_candidate(candidate, rows):
    source=candidate["source"]
    matches=[r["chunk_text"] for r in rows if r["document_id"]==source["document_id"]]
    if len(matches)!=1: return False
    body=matches[0]; start=source["start"]; end=source["end"]
    if not 0<=start<end<=len(body) or body[start:end]!=source["text"] or hashlib.sha256(body.encode()).hexdigest()!=source["sha256"]: return False
    # Require whole source clause, not a cherry-picked substring of a negated or quoted statement.
    if body.strip()!=source["text"].strip(): return False
    s,o=candidate["subject"],candidate["object"]
    forms=FORMS.get(candidate["relation"])
    if not forms or candidate.get("polarity")=="negative" or not ENTITY.fullmatch(s) or not ENTITY.fullmatch(o) or UNSAFE.search(s+" "+o): return False
    return body.strip() in {f"{s} {forms[0]} {o}.",f"{o} {forms[1]} {s}."}

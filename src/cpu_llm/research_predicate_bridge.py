"""Research candidate extraction only; never inject candidates into inference."""
import hashlib
import re

_ENTITY = r"[A-Z][\w'-]*(?: [A-Z][\w'-]*){0,5}"
_RULES = {
    "authored": re.compile(rf"(?P<subject>{_ENTITY}) wrote (?P<object>{_ENTITY})\."),
    "founded": re.compile(rf"(?P<subject>{_ENTITY}) founded (?P<object>{_ENTITY})\."),
    "born_in": re.compile(rf"(?P<subject>{_ENTITY}) was born in (?P<object>{_ENTITY})\."),
    "employed_by": re.compile(rf"(?P<subject>{_ENTITY}) works for (?P<object>{_ENTITY})\."),
}
_UNSAFE = re.compile(r"\b(?:not|never|if|unless|may|might|could|would|allegedly|formerly|reportedly|and|or)\b", re.I)

def candidates(document_id, text):
    if _UNSAFE.search(text):
        return []
    body = text.strip()
    offset = len(text)-len(text.lstrip())
    for relation, pattern in _RULES.items():
        match = pattern.fullmatch(body)
        if match:
            if any(match[k].casefold() in {"he","she","it","they","we","i","you","this","that","these","those","someone","everyone"} for k in ("subject","object")):
                continue
            return [dict(subject=match["subject"], relation=relation, object=match["object"],
                source=dict(document_id=document_id, start=offset, end=offset+len(body),
                    text=body, sha256=hashlib.sha256(text.encode()).hexdigest()),
                status="unverified_candidate")]
    return []

def replay(candidate, document_id, text):
    """Check exact reproducibility, not independent semantic entailment."""
    return candidate in candidates(document_id,text)

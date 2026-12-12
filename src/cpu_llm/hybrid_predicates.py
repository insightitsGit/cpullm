"""Research candidate orchestration. No automatic semantic promotion."""
import hashlib
import json
from copy import deepcopy
from cpu_llm.access import source_allowed
from cpu_llm.research_predicate_bridge import candidates

def _normalize(item, sources, provider):
    if not isinstance(item, dict):
        raise ValueError("candidate")
    s=item["source"]
    doc=s["document_id"]
    body=sources[doc]
    start,end=s["start"],s["end"]
    if type(start) is not int or type(end) is not int or not 0<=start<end<=len(body):
        raise ValueError("span")
    if body[start:end]!=s["text"] or hashlib.sha256(body.encode()).hexdigest()!=s["sha256"]:
        raise ValueError("provenance")
    fields={k:item[k] for k in ("subject","relation","object")}
    if any(not isinstance(v,str) or not v.strip() or len(v)>512 for v in fields.values()):
        raise ValueError("predicate")
    polarity=item.get("polarity","unknown")
    qualifiers=item.get("qualifiers",[])
    if polarity not in ("positive","negative","unknown") or not isinstance(qualifiers,list) or len(qualifiers)>32 or any(not isinstance(q,str) or len(q)>512 for q in qualifiers):
        raise ValueError("qualifiers")
    return dict(**fields,polarity=polarity,qualifiers=list(qualifiers),
                source=dict(document_id=doc,start=start,end=end,text=body[start:end],sha256=s["sha256"]),
                provider=provider,status="unverified_candidate")

def extract_predicates(rows, *, scope=None, mode="offline", local_provider=None,
                       llm_provider=None, allow_llm=False, timeout=10.0):
    if mode not in ("offline","hybrid","llm_assisted") or not 0<timeout<=120:
        raise ValueError("configuration")
    sources={}
    chars=0
    for row in rows:
        doc=row["document_id"]
        if not source_allowed(doc,scope):
            continue
        body=row["chunk_text"]
        if not isinstance(doc,str) or not isinstance(body,str) or doc in sources:
            raise ValueError("invalid source")
        sources[doc]=body
        chars+=len(body)
        if len(sources)>1000 or chars>2000000:
            raise ValueError("source budget")
    scoped=[dict(document_id=k,chunk_text=v) for k,v in sorted(sources.items())]
    output=[]
    events=[]
    for row in scoped:
        for item in candidates(row["document_id"],row["chunk_text"]):
            output.append(_normalize(dict(item,polarity="positive"),sources,"python_rules:v1"))
    def augment(provider,name):
        try:
            batch=provider(deepcopy(scoped),timeout=timeout)
            if not isinstance(batch,list) or len(batch)>5000:
                raise ValueError("provider batch")
            normalized=[_normalize(item,sources,name) for item in batch]
        except TimeoutError:
            events.append(dict(provider=name,status="timeout"))
        except Exception:
            events.append(dict(provider=name,status="failed_or_invalid"))
        else:
            output.extend(normalized)
            events.append(dict(provider=name,status="ok"))
    if local_provider is not None:
        augment(local_provider,"local_adapter:v1")
    if mode!="offline":
        if not allow_llm:
            events.append(dict(provider="llm_adapter:v1",status="disabled"))
        elif llm_provider is None:
            events.append(dict(provider="llm_adapter:v1",status="unavailable"))
        else:
            augment(llm_provider,"llm_adapter:v1")
    unique={json.dumps(item,sort_keys=True):item for item in output}
    return dict(mode=mode,candidates=[unique[k] for k in sorted(unique)],events=events,
                fallback_used=any(e["status"]!="ok" for e in events),
                semantic_verified=False,source_count=len(sources))

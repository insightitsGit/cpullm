"""Exact rational axis displacements in one explicit frame and unit."""
from fractions import Fraction
from collections import defaultdict, deque
from cpu_llm.inference import digest

def metric_deduce(facts, subject, object_, axis, frame, unit):
    if axis not in ("x","y","z") or not all(isinstance(v,str) and v.strip() for v in (subject,object_,frame,unit)):
        raise ValueError("Explicit identities, axis, frame and unit required")
    if len(facts)>10000: raise ValueError("Fact budget exceeded")
    normalized=[]
    for f in facts:
        if f["axis"] not in ("x","y","z") or not all(isinstance(f[k],str) and f[k].strip() for k in ("id","subject","object","frame","unit")):
            raise ValueError("Invalid metric fact")
        if not isinstance(f["delta"],(str,int)) or isinstance(f["delta"],bool) or len(str(f["delta"]))>64:
            raise ValueError("Use bounded exact rational strings or integers")
        normalized.append({**{k:f[k] for k in ("id","subject","object","axis","frame","unit")},"delta":str(Fraction(f["delta"]))})
    normalized.sort(key=lambda f:f["id"])
    if len({f["id"] for f in normalized})!=len(normalized): raise ValueError("Duplicate fact ID")
    graph=defaultdict(list)
    for f in normalized:
        if (f["axis"],f["frame"],f["unit"])!=(axis,frame,unit): continue
        a,b,d=f["subject"],f["object"],Fraction(f["delta"])
        graph[b].append((a,d,f["id"]))
        graph[a].append((b,-d,f["id"]))
    values={object_:Fraction(0)}
    paths={object_:[]}
    queue=deque([object_])
    conflicts=[]
    while queue:
        node=queue.popleft()
        for other,delta,identifier in graph[node]:
            candidate=values[node]+delta
            if other not in values:
                values[other]=candidate
                paths[other]=paths[node]+[identifier]
                queue.append(other)
            elif values[other]!=candidate:
                conflicts.append(dict(edge=identifier,existing=str(values[other]),proposed=str(candidate),paths=[paths[node],paths[other]]))
    verdict="CONFLICT" if conflicts else "ENTAILED_BY_RULES" if subject in values else "INSUFFICIENT_SUPPORT"
    receipt=dict(schema="metric-axis-v1",query=dict(subject=subject,object_=object_,axis=axis,frame=frame,unit=unit),facts_digest=digest(normalized),verdict=verdict,delta=str(values[subject]) if verdict=="ENTAILED_BY_RULES" else None,proof=paths.get(subject,[]),conflicts=conflicts)
    receipt["audit_hash"]=digest(receipt)
    return receipt

def verify_metric(receipt,facts):
    try: return metric_deduce(facts,**receipt["query"])==receipt
    except (KeyError,TypeError,ValueError,ZeroDivisionError): return False

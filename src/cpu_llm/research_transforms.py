"""Exact rational rigid transforms; explicit frame graph, no inferred rotations."""
from fractions import Fraction as F
from collections import defaultdict,deque
from cpu_llm.inference import digest

def scalar(v):
    if isinstance(v,bool) or not isinstance(v,(str,int)) or len(str(v))>64: raise ValueError("Exact bounded rational required")
    return F(v)

def transpose(m): return tuple(zip(*m))
def mv(m,v): return tuple(sum((a*b for a,b in zip(row,v)),F(0)) for row in m)
def mm(a,b): return tuple(mv(transpose(b),row) for row in a)
def add(a,b): return tuple(x+y for x,y in zip(a,b))
def compose(a,b): return mm(a[0],b[0]),add(mv(a[0],b[1]),a[1])
def inverse(a):
    r=transpose(a[0])
    return r,tuple(-v for v in mv(r,a[1]))
def identity(n): return tuple(tuple(F(i==j) for j in range(n)) for i in range(n)),(F(0),)*n
def determinant(m):
    if len(m)==2: return m[0][0]*m[1][1]-m[0][1]*m[1][0]
    return sum(((-1)**i*m[0][i]*determinant(tuple(tuple(row[j] for j in range(3) if j!=i) for row in m[1:])) for i in range(3)),F(0))
def encode(t): return dict(rotation=[[str(v) for v in row] for row in t[0]],translation=[str(v) for v in t[1]])

def transform_point(facts,point,source,target,unit):
    n=len(point)
    if n not in (2,3) or len(facts)>256 or not all(isinstance(v,str) and v.strip() for v in (source,target,unit)): raise ValueError("Invalid frame query or budget")
    point=tuple(map(scalar,point))
    graph=defaultdict(list)
    normalized=[]
    for f in facts:
        if not all(isinstance(f[k],str) and f[k].strip() for k in ("id","source","target","unit")): raise ValueError("Invalid frame identity")
        r=tuple(tuple(map(scalar,row)) for row in f["rotation"])
        t=tuple(map(scalar,f["translation"]))
        if len(r)!=n or any(len(row)!=n for row in r) or len(t)!=n or mm(r,transpose(r))!=identity(n)[0] or determinant(r)!=1: raise ValueError("Expected proper orthogonal rotation")
        normalized.append({**{k:f[k] for k in ("id","source","target","unit")},**encode((r,t))})
    normalized.sort(key=lambda f:f["id"])
    if len({f["id"] for f in normalized})!=len(normalized): raise ValueError("Duplicate transform ID")
    for f in normalized:
        if f["unit"]!=unit: continue
        a,b=f["source"],f["target"]
        tr=tuple(tuple(map(F,row)) for row in f["rotation"]),tuple(map(F,f["translation"]))
        graph[a].append((b,tr,f["id"]))
        graph[b].append((a,inverse(tr),f["id"]))
    values={source:identity(n)}
    paths={source:[]}
    queue=deque([source])
    conflicts=[]
    while queue:
        a=queue.popleft()
        for b,tr,i in graph[a]:
            candidate=compose(tr,values[a])
            if b not in values:
                values[b]=candidate
                paths[b]=paths[a]+[i]
                queue.append(b)
            elif values[b]!=candidate: conflicts.append(i)
    verdict="CONFLICT" if conflicts else "ENTAILED_BY_RULES" if target in values else "INSUFFICIENT_SUPPORT"
    result=dict(schema="rigid-frame-v1",query=dict(point=list(map(str,point)),source=source,target=target,unit=unit),facts_digest=digest(normalized),verdict=verdict,point=[str(v) for v in add(mv(values[target][0],point),values[target][1])] if verdict=="ENTAILED_BY_RULES" else None,transform=encode(values[target]) if verdict=="ENTAILED_BY_RULES" else None,proof=paths.get(target,[]),conflicts=sorted(set(conflicts)))
    result["audit_hash"]=digest(result)
    return result

def verify_transform(receipt,facts):
    try: return transform_point(facts,**receipt["query"])==receipt
    except (ValueError,TypeError,KeyError,ZeroDivisionError): return False

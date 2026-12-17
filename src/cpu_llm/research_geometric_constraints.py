"""Exact predicates over supplied Cartesian primitives, not a general solver."""
from fractions import Fraction as F
from cpu_llm.research_transforms import scalar
from cpu_llm.inference import digest

def vector(v,n):
    if len(v)!=n: raise ValueError("Dimension mismatch")
    return tuple(map(scalar,v))
def sub(a,b): return tuple(x-y for x,y in zip(a,b))
def dot(a,b): return sum((x*y for x,y in zip(a,b)),F(0))
def cross(a,b): return a[0]*b[1]-a[1]*b[0]
def line(v):
    a,b=(vector(p,2) for p in v)
    d=sub(b,a)
    if not any(d): raise ValueError("Degenerate line")
    return a,d
def bounds(v,n):
    a,b=(vector(p,n) for p in v)
    if any(x>y for x,y in zip(a,b)): raise ValueError("Invalid bounds")
    return a,b

def evaluate_geometry(operation,left,right,frame,unit,dimension=2):
    if dimension not in (2,3) or not all(isinstance(v,str) and v.strip() for v in (frame,unit)): raise ValueError("Explicit frame and unit required")
    if operation in ("parallel","perpendicular","line_intersection"):
        if dimension!=2: raise ValueError("Line predicates currently 2D only")
        a,u=line(left); b,v=line(right)
        det=cross(u,v)
        if operation=="parallel": result={"value":det==0}
        elif operation=="perpendicular": result={"value":dot(u,v)==0}
        elif det==0: result={"kind":"coincident" if cross(sub(b,a),u)==0 else "parallel_disjoint"}
        else:
            t=cross(sub(b,a),v)/det
            result={"kind":"point","point":[str(x+t*y) for x,y in zip(a,u)]}
    elif operation in ("box_contains","box_intersects"):
        a,b=bounds(left,dimension); c,d=bounds(right,dimension)
        if operation=="box_contains": result={"value":all(x<=z<=w<=y for x,y,z,w in zip(a,b,c,d))}
        else: result={"value":all(max(x,z)<=min(y,w) for x,y,z,w in zip(a,b,c,d))}
    else: raise ValueError("Unsupported geometric operation")
    receipt=dict(schema="geometric-predicates-v1",query=dict(operation=operation,left=left,right=right,frame=frame,unit=unit,dimension=dimension),result=result)
    receipt["audit_hash"]=digest(receipt)
    return receipt

def verify_geometric(receipt):
    try: return evaluate_geometry(**receipt["query"])==receipt
    except (ValueError,TypeError,KeyError,ZeroDivisionError): return False

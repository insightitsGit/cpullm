"""Exact relative geometry over explicitly selected orthogonal Cartesian axes."""
from fractions import Fraction
from math import isqrt
from cpu_llm.inference import digest
from cpu_llm.research_metric_spatial import metric_deduce

def geometry_deduce(facts,subject,object_,frame,unit,dimension=3):
    if dimension not in (2,3): raise ValueError("Dimension must be 2 or 3")
    axes=("x","y","z")[:dimension]
    receipts={axis:metric_deduce(facts,subject,object_,axis,frame,unit) for axis in axes}
    verdicts=[r["verdict"] for r in receipts.values()]
    verdict="CONFLICT" if "CONFLICT" in verdicts else "ENTAILED_BY_RULES" if all(v=="ENTAILED_BY_RULES" for v in verdicts) else "INSUFFICIENT_SUPPORT"
    coordinates={a:r["delta"] for a,r in receipts.items()}
    squared=distance=None
    if verdict=="ENTAILED_BY_RULES":
        value=sum((Fraction(v)**2 for v in coordinates.values()),Fraction(0))
        squared=str(value)
        n,d=isqrt(value.numerator),isqrt(value.denominator)
        distance=str(Fraction(n,d)) if n*n==value.numerator and d*d==value.denominator else f"sqrt({squared})"
    result=dict(schema="relative-cartesian-v1",query=dict(subject=subject,object_=object_,frame=frame,unit=unit,dimension=dimension),verdict=verdict,coordinates=coordinates,distance_squared=squared,distance_exact=distance,axis_receipts=receipts)
    result["audit_hash"]=digest(result)
    return result

def verify_geometry(receipt,facts):
    try: return geometry_deduce(facts,**receipt["query"])==receipt
    except (KeyError,TypeError,ValueError,ZeroDivisionError): return False

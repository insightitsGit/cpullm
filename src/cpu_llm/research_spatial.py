"""Structured directional constraints; no implicit frame transforms."""
from cpu_llm.inference import InferenceRequest, digest
from cpu_llm.research_goal_inference import goal_deduce

DIRECTIONS={"right_of":("x",False),"left_of":("x",True),"above":("y",False),"below":("y",True)}

def spatial_deduce(facts, subject, relation, object_, frame):
    if relation not in DIRECTIONS or not isinstance(frame,str) or not frame.strip():
        raise ValueError("Explicit frame and supported direction required")
    axis,reverse=DIRECTIONS[relation]
    normalized=[]
    for f in facts:
        if f["relation"] not in DIRECTIONS or not isinstance(f["frame"],str) or not f["frame"].strip():
            raise ValueError("Invalid spatial fact")
        if not all(isinstance(f[k],str) and f[k].strip() for k in ("id","subject","object")):
            raise ValueError("Invalid spatial identity")
        normalized.append({k:f[k] for k in ("id","subject","relation","object","frame")})
    normalized.sort(key=lambda f:f["id"])
    if len({f["id"] for f in normalized})!=len(normalized):
        raise ValueError("Duplicate fact ID")
    names=sorted({subject,object_}|{f[k] for f in normalized for k in ("subject","object")})
    labels={name:f"Entity{i}" for i,name in enumerate(names)}
    rows=[]
    for f in normalized:
        ax,rev=DIRECTIONS[f["relation"]]
        if f["frame"]!=frame or ax!=axis: continue
        a,b=f["subject"],f["object"]
        if rev: a,b=b,a
        rows.append(dict(document_id=f["id"],chunk_text=f"{labels[a]} is bigger than {labels[b]}."))
    a,b=(object_,subject) if reverse else (subject,object_)
    req=InferenceRequest(labels[a],"bigger_than",labels[b],max_hops=10)
    proof=goal_deduce(rows,req)
    receipt=dict(schema="directional-spatial-v1",query=dict(subject=subject,relation=relation,object=object_,frame=frame),facts_digest=digest(normalized),labels=labels,verdict=proof["verdict"],ordering_receipt=proof)
    receipt["audit_hash"]=digest(receipt)
    return receipt

def verify_spatial(receipt,facts):
    try:
        q=receipt["query"]
        return spatial_deduce(facts,q["subject"],q["relation"],q["object"],q["frame"])==receipt
    except (KeyError,TypeError,ValueError):
        return False

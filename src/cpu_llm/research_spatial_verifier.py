"""Independent certificate checks for exact metric axis receipts."""
from fractions import Fraction
from cpu_llm.inference import digest

def verify_metric_certificate(receipt,facts):
    try:
        q=receipt["query"]
        if receipt["schema"]!="metric-axis-v1" or receipt["verdict"]!="ENTAILED_BY_RULES": return False
        if digest({k:v for k,v in receipt.items() if k!="audit_hash"})!=receipt["audit_hash"]: return False
        normalized=sorted([{**{k:f[k] for k in ("id","subject","object","axis","frame","unit")},"delta":str(Fraction(f["delta"]))} for f in facts],key=lambda f:f["id"])
        if digest(normalized)!=receipt["facts_digest"] or len({f["id"] for f in normalized})!=len(normalized): return False
        selected={f["id"]:f for f in normalized if all(f[k]==q[k] for k in ("axis","frame","unit"))}
        node=q["object_"]; total=Fraction(0)
        for i in receipt["proof"]:
            f=selected[i]; d=Fraction(f["delta"])
            if node==f["object"]: node=f["subject"]; total+=d
            elif node==f["subject"]: node=f["object"]; total-=d
            else: return False
        if node!=q["subject"] or total!=Fraction(receipt["delta"]): return False
        # Independently solve consistency by repeated constraint relaxation.
        values={q["object_"]:Fraction(0)}
        pending=list(selected.values())
        while pending:
            remaining=[]
            for f in pending:
                a,b,d=f["subject"],f["object"],Fraction(f["delta"])
                if a in values and b in values:
                    if values[a]-values[b]!=d: return False
                elif a in values: values[b]=values[a]-d
                elif b in values: values[a]=values[b]+d
                else: remaining.append(f)
            if len(remaining)==len(pending): break
            pending=remaining
        return values.get(q["subject"])==total and not receipt["conflicts"]
    except (KeyError,ValueError,TypeError,ZeroDivisionError): return False

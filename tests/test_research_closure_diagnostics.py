import json
from unittest.mock import patch
import cpu_llm.inference as inf

def test_closure_diagnostics():
    report=[]
    for edges in (5,10,15,20,25):
        rows=[dict(document_id=f"s-{i}",chunk_text=f"Entity{i} is bigger than Entity{i+1}.") for i in range(edges)]
        for budget in (10000,50000,100000):
            req=inf.InferenceRequest("Entity0","bigger_than",f"Entity{edges}",max_hops=10,max_operations=budget)
            prepared=inf.PreparedInference(rows)
            original=inf._applications
            counts=dict(binary=0,unary=0,productive_binary=0)
            def counted(*args):
                result=original(*args)
                kind="binary" if len(args)==2 else "unary"
                counts[kind]+=1
                if kind=="binary" and result:
                    counts["productive_binary"]+=1
                return result
            with patch.object(inf,"_applications",counted):
                steps,predicates,capped,facts=prepared.closure(req)
            target=(req.subject,req.relation,req.object,False)
            receipt=prepared.deduce(req)
            report.append(dict(edges=edges,budget=budget,**counts,states=len(steps),facts=facts,
                target_found=target in predicates,target_depth=predicates.get(target,{}).get("depth"),
                capped=capped,verdict=receipt["verdict"],proof_steps=len(receipt["proof"]),
                proof_verified=receipt["proof_verified"]))
    print("CLOSURE_DIAGNOSTICS="+json.dumps(report,sort_keys=True))
    assert len(report)==15

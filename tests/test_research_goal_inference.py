import json
import time
from cpu_llm.inference import InferenceRequest, PreparedInference, verify_proof
from cpu_llm.research_goal_inference import GoalPrepared

def rows(texts):
    return [dict(document_id=f"d-{i}",chunk_text=t) for i,t in enumerate(texts)]

def test_goal_scaling():
    report=[]
    for n in (10,20,25,50,100,200,256):
        source=rows([f"Entity{i} is bigger than Entity{i+1}." for i in range(n)])
        req=InferenceRequest("Entity0","bigger_than",f"Entity{n}",max_hops=10)
        start=time.perf_counter()
        result=GoalPrepared(source).deduce(req)
        report.append(dict(edges=n,ms=(time.perf_counter()-start)*1000,states=result["visited_states"],verdict=result["verdict"],proof_steps=len(result["proof"])))
        assert result["verdict"]=="ENTAILED_BY_RULES"
        assert verify_proof(result["proof"],source,req)
        assert result==GoalPrepared(list(reversed(source))).deduce(req)
    print("GOAL_SCALING="+json.dumps(report))

def test_goal_conflicts():
    for extra,expected in [
        ([], "ENTAILED_BY_RULES"),
        (["Alpha is not bigger than Gamma."],"CONFLICT"),
        (["Beta is not bigger than Gamma."],"CONFLICT"),
        (["Gamma is bigger than Alpha."],"CONFLICT"),
        (["Gamma is bigger than Beta."],"CONFLICT")]:
        source=rows(["Alpha is bigger than Beta.","Beta is bigger than Gamma."]+extra)
        req=InferenceRequest("Alpha","bigger_than","Gamma",max_hops=10)
        assert GoalPrepared(source).deduce(req)["verdict"]==expected
    source=rows(["Alpha is bigger than Beta."])
    assert GoalPrepared(source).deduce(req)["verdict"]=="INSUFFICIENT_SUPPORT"
    assert GoalPrepared(rows(["Alpha is bigger than Beta.","Beta is bigger than Gamma."])).deduce(InferenceRequest("Alpha","bigger_than","Gamma",max_operations=1))["verdict"]=="BUDGET_EXHAUSTED"

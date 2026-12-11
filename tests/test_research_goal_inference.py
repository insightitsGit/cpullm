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


def test_goal_adversarial():
    from cpu_llm.research_goal_inference import goal_deduce, verify_goal_receipt
    import copy
    cases=[
        (["Alpha is bigger than Beta.","Beta is bigger than Gamma.","Alpha is bigger than Delta.","Delta is bigger than Gamma."],"ENTAILED_BY_RULES"),
        (["Alpha is bigger than Beta.","Beta is bigger than Gamma.","Gamma is bigger than Delta.","Delta is bigger than Alpha."],"CONFLICT"),
        (["Alpha is bigger than Beta.","Delta is bigger than Gamma."],"INSUFFICIENT_SUPPORT"),
        (["Gamma is bigger than Beta.","Beta is bigger than Alpha."],"INSUFFICIENT_SUPPORT"),
        (["Alpha is not bigger than Gamma."],"CONTRADICTED_BY_RULES"),
    ]
    req=InferenceRequest("Alpha","bigger_than","Gamma",max_hops=10)
    for texts,expected in cases:
        source=rows(texts)
        receipt=goal_deduce(source,req)
        assert receipt["verdict"]==expected
        assert PreparedInference(source).deduce(req)["verdict"]==expected
        assert verify_goal_receipt(receipt,source)
        assert verify_goal_receipt(receipt,list(reversed(source)))
        tampered=copy.deepcopy(receipt)
        tampered["verdict"]="INVALID"
        assert not verify_goal_receipt(tampered,source)
        assert not verify_goal_receipt(receipt,source[:-1])
    source=rows(cases[0][0])
    assert goal_deduce(source,req,scope=["d-0"])["verdict"]=="INSUFFICIENT_SUPPORT"


def test_goal_taxonomy():
    from cpu_llm.research_goal_inference import goal_deduce, verify_goal_receipt
    report=[]
    for n in (5,20,50,100,200,256):
        source=rows([f"Class{i} is a subclass of Class{i+1}." for i in range(n)])
        req=InferenceRequest("Class0","subclass_of",f"Class{n}",max_hops=10)
        start=time.perf_counter()
        receipt=goal_deduce(source,req)
        report.append(dict(edges=n,ms=(time.perf_counter()-start)*1000,states=receipt["visited_states"],verdict=receipt["verdict"]))
        assert receipt["verdict"]=="ENTAILED_BY_RULES"
        assert verify_goal_receipt(receipt,source)
        if n==5: assert PreparedInference(source).deduce(req)["verdict"]==receipt["verdict"]
    print("GOAL_TAXONOMY="+json.dumps(report))
    source=rows(["Alpha is a subclass of Beta.","Beta is a subclass of Alpha."])
    req=InferenceRequest("Alpha","subclass_of","Beta")
    assert GoalPrepared(source).deduce(req)["verdict"]==PreparedInference(source).deduce(req)["verdict"]=="ENTAILED_BY_RULES"


def test_goal_membership():
    from cpu_llm.research_goal_inference import goal_deduce, verify_goal_receipt
    report=[]
    for n in (5,20,50,100,200,255):
        source=rows(["Alpha is a member of Class0."]+[f"Class{i} is a subclass of Class{i+1}." for i in range(n)])
        req=InferenceRequest("Alpha","member_of",f"Class{n}",max_hops=10)
        start=time.perf_counter()
        receipt=goal_deduce(source,req)
        report.append(dict(edges=n+1,ms=(time.perf_counter()-start)*1000,states=receipt["visited_states"],verdict=receipt["verdict"]))
        assert receipt["verdict"]=="ENTAILED_BY_RULES"
        assert verify_goal_receipt(receipt,source)
        if n==5: assert PreparedInference(source).deduce(req)["verdict"]==receipt["verdict"]
    print("GOAL_MEMBERSHIP="+json.dumps(report))


def test_goal_universal():
    from cpu_llm.research_goal_inference import goal_deduce, verify_goal_receipt
    report=[]
    for rel in ("has","requires"):
        for n in (5,20,50,100,200,254):
            source=rows(["Alpha is a member of Class0."]+[f"Class{i} is a subclass of Class{i+1}." for i in range(n)]+[f"Every Class{n} {rel} Token."])
            req=InferenceRequest("Alpha",rel,"Token",max_hops=10)
            start=time.perf_counter()
            receipt=goal_deduce(source,req)
            report.append(dict(relation=rel,edges=n+2,ms=(time.perf_counter()-start)*1000,states=receipt["visited_states"],verdict=receipt["verdict"]))
            assert receipt["verdict"]=="ENTAILED_BY_RULES"
            assert verify_goal_receipt(receipt,source)
            if n==5: assert PreparedInference(source).deduce(req)["verdict"]==receipt["verdict"]
    print("GOAL_UNIVERSAL="+json.dumps(report))


def test_goal_physical():
    from cpu_llm.research_goal_inference import goal_deduce, verify_goal_receipt
    report=[]
    for n in (5,20,50,100,200,255):
        source=rows([f"Part{i} is a physical part of Part{i+1}." for i in range(n)]+[f"Part{n} is located in Room."])
        for a,rel,b in (("Part0","physical_part_of",f"Part{n}"),(f"Part{n}","physically_contains","Part0"),("Part0","located_in","Room")):
            req=InferenceRequest(a,rel,b,max_hops=10)
            start=time.perf_counter()
            receipt=goal_deduce(source,req)
            report.append(dict(relation=rel,edges=n+1,ms=(time.perf_counter()-start)*1000,states=receipt["visited_states"],verdict=receipt["verdict"]))
            assert receipt["verdict"]=="ENTAILED_BY_RULES"
            assert verify_goal_receipt(receipt,source)
            if n==5: assert PreparedInference(source).deduce(req)["verdict"]==receipt["verdict"]
    source=rows(["Alpha is located in Beta.","Beta is located in Gamma."])
    req=InferenceRequest("Alpha","located_in","Gamma")
    assert goal_deduce(source,req)["verdict"]=="INSUFFICIENT_SUPPORT"
    print("GOAL_PHYSICAL="+json.dumps(report))


def test_goal_differential_graphs():
    import random
    from cpu_llm.research_goal_inference import goal_deduce, verify_goal_receipt
    from cpu_llm.inference import verify_proof
    report=[]
    for rel,phrase in (("bigger_than","is bigger than"),("subclass_of","is a subclass of"),("physical_part_of","is a physical part of")):
        for seed in range(40):
            rng=random.Random(seed)
            names=[f"Node{i}" for i in range(7)]
            texts=[]
            for a in names:
                for b in names:
                    if a!=b and rng.random()<0.18:
                        texts.append(f"{a} {phrase} {b}.")
            if seed%3==0:
                texts.append(f"Node0 {phrase.replace('is ','is not ',1)} Node6.")
            source=rows(texts)
            req=InferenceRequest("Node0",rel,"Node6",max_hops=10)
            baseline=PreparedInference(source).deduce(req)
            goal=goal_deduce(source,req)
            assert verify_proof(goal["proof"],source,req)
            assert verify_goal_receipt(goal,source)
            assert goal==goal_deduce(list(reversed(source)),req)
            report.append(dict(relation=rel,seed=seed,baseline=baseline["verdict"],goal=goal["verdict"],match=baseline["verdict"]==goal["verdict"],texts=texts))
    print("GOAL_DIFFERENTIAL="+json.dumps(report))
    # Diagnostic only: disagreements must be reviewed, not hidden by changing expectations.
    assert len(report)==120

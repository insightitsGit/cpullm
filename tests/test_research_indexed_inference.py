import json
import random
import time
import cpu_llm.inference as inf
from cpu_llm.research_indexed_inference import indexed_closure, incremental_closure

class IndexedPrepared(inf.PreparedInference):
    def closure(self, request):
        facts=[f for f in self.facts if f["relation"] in inf._family(request.relation)]
        steps,predicates,capped=indexed_closure(request,facts[:request.max_predicates])
        return steps,predicates,capped or len(facts)>request.max_predicates,len(facts)

class IncrementalPrepared(inf.PreparedInference):
    def closure(self, request):
        facts=[f for f in self.facts if f["relation"] in inf._family(request.relation)]
        steps,predicates,capped=incremental_closure(request,facts[:request.max_predicates])
        return steps,predicates,capped or len(facts)>request.max_predicates,len(facts)

def rows(texts):
    return [dict(document_id=f"d-{i}",chunk_text=t) for i,t in enumerate(texts)]

def test_parity():
    cases=[
        ("bigger_than",["Alpha is bigger than Beta.","Beta is bigger than Gamma."]),
        ("bigger_than",["Alpha is bigger than Beta.","Beta is bigger than Gamma.","Alpha is not bigger than Gamma."]),
        ("bigger_than",["Alpha is bigger than Beta.","Gamma is bigger than Alpha.","Beta is bigger than Gamma."]),
        ("member_of",["Alpha is a member of Beta.","Beta is a subclass of Gamma."]),
        ("physical_part_of",["Alpha is a physical part of Beta.","Beta is a physical part of Gamma."]),
        ("located_in",["Alpha is a physical part of Beta.","Beta is located in Gamma."]),
        ("has",["Alpha is a member of Beta.","Every Beta has Gamma."]),
        ("requires",["Alpha is a member of Beta.","Every Beta requires Gamma."]),
        ("subclass_of",["Alpha is a subclass of Beta.","Beta is a subclass of Gamma."]),
        ("physically_contains",["Gamma is a physical part of Alpha."]),
        ("bigger_than",["Alpha is bigger than Beta."])]
    for relation,texts in cases:
        source=rows(texts)
        req=inf.InferenceRequest("Alpha",relation,"Gamma",max_hops=10)
        expected=inf.PreparedInference(source).deduce(req)
        assert expected==IndexedPrepared(source).deduce(req)
        assert expected==IndexedPrepared(list(reversed(source))).deduce(req)
        assert expected==IncrementalPrepared(source).deduce(req)
        assert expected==IncrementalPrepared(list(reversed(source))).deduce(req)

def test_scaling():
    report=[]
    for n in (5,10,15,20,25,50,100):
        source=rows([f"Entity{i} is bigger than Entity{i+1}." for i in range(n)])
        req=inf.InferenceRequest("Entity0","bigger_than",f"Entity{n}",max_hops=10)
        for cls in (inf.PreparedInference,IndexedPrepared,IncrementalPrepared):
            start=time.perf_counter()
            result=cls(source).deduce(req)
            report.append(dict(edges=n,method=cls.__name__,verdict=result["verdict"],states=result["visited_states"],ms=(time.perf_counter()-start)*1000,verified=result["proof_verified"]))
            if cls is not inf.PreparedInference and n<=20:
                assert result["verdict"]=="ENTAILED_BY_RULES"
    print("INDEXED_SCALING="+json.dumps(report))

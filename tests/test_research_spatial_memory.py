from cpu_llm.research_spatial_memory import SpatialMemory
from cpu_llm.research_spatial_verifier import verify_metric_certificate
from cpu_llm.research_metric_spatial import metric_deduce
from cpu_llm.inference import digest

def fact(i,a,b,d):
    return dict(id=i,subject=a,object=b,delta=d,axis="x",frame="room",unit="m")

def test_certificate():
    facts=[fact("a","B","A",3),fact("b","C","B",5)]
    r=metric_deduce(facts,"C","A","x","room","m")
    assert verify_metric_certificate(r,facts)
    r["delta"]="9"
    r["audit_hash"]=digest({k:v for k,v in r.items() if k!="audit_hash"})
    assert not verify_metric_certificate(r,facts)

def test_memory(tmp_path):
    p=tmp_path/"spatial.db"
    m=SpatialMemory(p,"one")
    def query(scope=None): return m.query("C","A","x","room","m",scope)
    m.put(fact("a","B","A",3)); m.put(fact("b","C","B",5))
    assert query()["receipt"]["delta"]=="8" and query()["certificate_verified"]
    assert query(["a"])["receipt"]["verdict"]=="INSUFFICIENT_SUPPORT"
    m.close(); m=SpatialMemory(p,"one")
    assert query()["revision"]==2
    other=SpatialMemory(p,"two")
    assert other.query("C","A","x","room","m")["receipt"]["verdict"]=="INSUFFICIENT_SUPPORT"
    m.put(fact("c","C","A",9))
    assert query()["receipt"]["verdict"]=="CONFLICT"
    m.delete("c")
    assert query()["certificate_verified"]
    m.close(); other.close()

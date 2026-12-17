import json
import time
from cpu_llm.inference import InferenceRequest
from cpu_llm.research_multihop import explore_inference
from cpu_llm.research_relational_memory import RelationalMemory

def test_updates(tmp_path):
    path=tmp_path/"memory.db"
    db=RelationalMemory(path,"one")
    req=InferenceRequest("Alpha","bigger_than","Gamma")
    db.put("a","Alpha is bigger than Beta.")
    assert db.query(req)["result"]["verdict"]=="INSUFFICIENT_SUPPORT"
    db.put("b","Beta is bigger than Gamma.")
    assert db.query(req)["result"]["verdict"]=="ENTAILED_BY_RULES"
    assert db.query(req,scope=["a"])["result"]["verdict"]=="INSUFFICIENT_SUPPORT"
    db.close()
    db=RelationalMemory(path,"one")
    assert db.query(req)["result"]["verdict"]=="ENTAILED_BY_RULES"
    other=RelationalMemory(path,"two")
    assert other.query(req)["result"]["verdict"]=="INSUFFICIENT_SUPPORT"
    other.put("a","Alpha is not bigger than Gamma.")
    assert db.query(req)["result"]["verdict"]=="ENTAILED_BY_RULES"
    other.close()
    db.put("c","Alpha is not bigger than Gamma.")
    assert db.query(req)["result"]["verdict"]=="CONFLICT"
    db.delete("c")
    assert db.query(req)["result"]["verdict"]=="ENTAILED_BY_RULES"
    db.put("b","Delta is bigger than Gamma.")
    assert db.query(req)["result"]["verdict"]=="INSUFFICIENT_SUPPORT"
    db.close()

def test_persistent_benchmark(tmp_path):
    report=[]
    for noise in (100,1000,9980):
        path=tmp_path/f"{noise}.db"
        db=RelationalMemory(path,"one")
        rows=[dict(document_id=f"s-{i}",chunk_text=f"Entity{i} is bigger than Entity{i+1}.") for i in range(10)]
        rows += [dict(document_id=f"n-{i}",chunk_text=f"Noise{i} is bigger than Other{i}.") for i in range(noise)]
        start=time.perf_counter()
        for row in rows: db.put(row["document_id"],row["chunk_text"])
        ingest=(time.perf_counter()-start)*1000
        req=InferenceRequest("Entity0","bigger_than","Entity10",max_hops=10)
        for i in range(5):
            start=time.perf_counter()
            base=explore_inference(rows,req)
            baseline=(time.perf_counter()-start)*1000
            start=time.perf_counter()
            result=db.query(req)
            elapsed=(time.perf_counter()-start)*1000
            assert base["selected_ids"]==result["selected_ids"]
            assert result["result"]["verdict"]==base["result"]["verdict"]=="ENTAILED_BY_RULES"
            assert result["result"]["proof_verified"]
            report.append(dict(noise=noise,repeat=i,ingest_ms=ingest,baseline_ms=baseline,persistent_ms=elapsed,storage_bytes=path.stat().st_size,examined_edges=result["examined_edges"]))
        db.close()
    print("RELATIONAL_MEMORY="+json.dumps(report))


def test_cache(tmp_path):
    db=RelationalMemory(tmp_path/"cache.db","one")
    db.put("a","Alpha is bigger than Beta.")
    db.put("b","Beta is bigger than Gamma.")
    req=InferenceRequest("Alpha","bigger_than","Gamma")
    first=db.query(req,cache=True)
    assert not first["cache_hit"]
    second=db.query(req,cache=True)
    assert second["cache_hit"]
    assert first["result"]==second["result"]
    assert not db.query(req,scope=["a"],cache=True)["cache_hit"]
    db.put("c","Alpha is not bigger than Gamma.")
    conflict=db.query(req,cache=True)
    assert not conflict["cache_hit"]
    assert conflict["result"]["verdict"]=="CONFLICT"
    db.delete("c")
    assert not db.query(req,cache=True)["cache_hit"]
    assert db.query(req,cache=True)["result"]["verdict"]=="ENTAILED_BY_RULES"
    db.close()


def test_goal_memory(tmp_path):
    db=RelationalMemory(tmp_path/"goal.db","one")
    report=[]
    for n in (20,50,100,200):
        for i in range(0 if n==20 else previous,n):
            db.put(f"s-{i}",f"Entity{i} is bigger than Entity{i+1}.")
        previous=n
        req=InferenceRequest("Entity0","bigger_than",f"Entity{n}",max_hops=10)
        for cache in (False,True,True):
            start=time.perf_counter()
            result=db.query(req,cache=cache,strategy="goal")
            report.append(dict(edges=n,cache=cache,hit=result["cache_hit"],ms=(time.perf_counter()-start)*1000,verdict=result["result"]["verdict"],states=result["result"]["visited_states"]))
            assert result["result"]["verdict"]=="ENTAILED_BY_RULES"
        assert result["cache_hit"]
        assert not db.query(req,cache=True)["cache_hit"]
    print("GOAL_MEMORY="+json.dumps(report))
    db.close()

import json,time
from pathlib import Path
import pyarrow.parquet as pq
from prepare_hotpot import rank
from cpu_llm.knowledge_graph import extract_facts
from cpu_llm.research_multihop import explore_inference
from cpu_llm.inference import PreparedInference

def main():
    smoke=PreparedInference([dict(document_id="0:0",chunk_text="Alpha is bigger than Beta.")])
    assert smoke.facts and smoke.facts[0]["source"]["document_id"]=="0:0"
    root=Path("build/hotpot-return")
    manifest=json.loads((root/"results/manifest.json").read_text())
    import hashlib
    assert hashlib.sha256((root/"data.parquet").read_bytes()).hexdigest()==manifest["dataset_sha256"]
    lookup={r["id"]:r for r in pq.read_table(root/"data.parquet").to_pylist()}
    out=[]
    for i in manifest["ids"]:
        r=lookup[i]; titles=r["context"]["title"]; sentences=r["context"]["sentences"]
        docs=[t+": "+" ".join(s) for t,s in zip(titles,sentences)]
        start=time.perf_counter()
        facts=[list(extract_facts(str(j),s)) for j,lines in enumerate(sentences) for s in lines]
        rows=[dict(document_id=f"{j}:{k}",chunk_text=s) for j,lines in enumerate(sentences) for k,s in enumerate(lines)]
        prepared=PreparedInference(rows)
        gold=set(r["supporting_facts"]["title"])
        covered={titles[int(f["source"]["document_id"].split(":")[0])] for f in prepared.facts}
        out.append(dict(id=i,graph_facts=sum(map(len,facts)),inference_facts=len(prepared.facts),support_documents_with_any_inference_fact=len(covered&gold),support_documents=len(gold),elapsed_ms=(time.perf_counter()-start)*1000))
    (root/"results/engine-coverage.json").write_text(json.dumps(out,indent=2))
    print("ENGINE_COVERAGE="+json.dumps(out))
if __name__=="__main__":main()

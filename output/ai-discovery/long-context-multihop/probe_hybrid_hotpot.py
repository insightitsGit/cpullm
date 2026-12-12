import hashlib,json,os,time
from pathlib import Path
from collections import Counter
import pyarrow.parquet as pq
from cpu_llm.predicate_nlp import make_spacy_provider
from cpu_llm.predicate_service import analyze_predicates

def main():
    root=Path("build/hotpot-return")
    manifest=json.loads((root/"results/manifest.json").read_text())
    archive=json.loads(Path("output/ai-discovery/long-context-multihop/source-audit-run-48748241617.json").read_text())
    identity=json.loads(archive["identity"].split("DATASET_IDENTITY=",1)[1])
    assert identity["ids"]==manifest["ids"]
    assert identity["sha256"]==manifest["dataset_sha256"]
    assert identity["revision"]==(root/"revision.txt").read_text().strip()
    assert hashlib.sha256((root/"data.parquet").read_bytes()).hexdigest()==manifest["dataset_sha256"]
    lookup={r["id"]:r for r in pq.read_table(root/"data.parquet").to_pylist()}
    local=make_spacy_provider(os.environ["RESEARCH_SPACY_MODEL"])
    import spacy
    from cpu_llm.predicate_open import open_provider
    nlp=spacy.load(os.environ["RESEARCH_SPACY_MODEL"])
    diagnostics={name:Counter() for name in ("closed_root","open_root","closed_clauses","open_clauses")}
    configs=[("python",{}),("python_nlp",dict(local_provider=local))]
    for name,ov,ac in [("closed_root",False,False),("open_root",True,False),("closed_clauses",False,True),("open_clauses",True,True)]:
        configs.append((name,dict(local_provider=open_provider(nlp,open_vocab=ov,all_clauses=ac,diagnostics=diagnostics[name]))))
    diagnostics["inherit_clauses"]=Counter()
    configs.append(("inherit_clauses",dict(local_provider=open_provider(nlp,diagnostics=diagnostics["inherit_clauses"],inherit=True))))
    configs.append(("clause_verified",dict(local_provider=open_provider(nlp,inherit=True),clause_verification=True)))
    output=[]
    for i in manifest["ids"]:
        r=lookup[i]; titles=r["context"]["title"]
        rows=[dict(document_id=f"{j}:{k}",chunk_text=s) for j,lines in enumerate(r["context"]["sentences"]) for k,s in enumerate(lines)]
        gold={f"{j}:{k}" for t,k in zip(r["supporting_facts"]["title"],r["supporting_facts"]["sent_id"]) for j,title in enumerate(titles) if title==t}
        record=dict(id=i,gold_ids=sorted(gold),modes={})
        for name,options in configs:
            start=time.perf_counter()
            result=analyze_predicates(rows,**options,timeout=120)
            record["modes"][name]=dict(candidates=result["candidates"],supported=result["source_supported"],events=result["events"],ms=(time.perf_counter()-start)*1000)
        output.append(record)
    summary={}
    for name,_ in configs:
        summary[name]={}
        for kind in ("candidates","supported"):
            counts=[{c["source"]["document_id"] for c in r["modes"][name][kind]}&set(r["gold_ids"]) for r in output]
            summary[name][kind]=dict(questions_with_gold=sum(bool(x) for x in counts),gold_sentences_covered=sum(map(len,counts)),relations=dict(Counter(c["relation"] for r in output for c in r["modes"][name][kind] if c["source"]["document_id"] in r["gold_ids"])))
        summary[name]["provider_failures"]=sum(any(e["status"]!="ok" for e in r["modes"][name]["events"]) for r in output)
    (root/"results/hybrid-coverage.json").write_text(json.dumps(dict(summary=summary,rows=output),indent=2))
    print("HYBRID_HOTPOT="+json.dumps(summary))
    print("OPEN_DIAGNOSTICS="+json.dumps(diagnostics))
if __name__=="__main__":main()

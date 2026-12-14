import json,time
from collections import Counter
from dataclasses import asdict
from pathlib import Path
import pyarrow.parquet as pq
from prepare_hotpot import rank
from cpu_llm.knowledge_graph import extract_facts, KnowledgeGraph
from tempfile import TemporaryDirectory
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
    persisted=[]
    audit=[]
    for i in manifest["ids"]:
        r=lookup[i]; titles=r["context"]["title"]; sentences=r["context"]["sentences"]
        docs=[t+": "+" ".join(s) for t,s in zip(titles,sentences)]
        start=time.perf_counter()
        facts=[list(extract_facts(f"{j}:{k}",s)) for j,lines in enumerate(sentences) for k,s in enumerate(lines)]
        rows=[dict(document_id=f"{j}:{k}",chunk_text=s) for j,lines in enumerate(sentences) for k,s in enumerate(lines)]
        prepared=PreparedInference(rows)
        gold=set(r["supporting_facts"]["title"])
        covered={titles[int(f["source"]["document_id"].split(":")[0])] for f in prepared.facts}
        gold_ids={f"{j}:{k}" for t,k in zip(r["supporting_facts"]["title"],r["supporting_facts"]["sent_id"]) for j,title in enumerate(titles) if title==t}
        with TemporaryDirectory() as tmp:
            db=Path(tmp)/'graph.sqlite'
            kg=KnowledgeGraph(db)
            kg.replace([(row['document_id'],row['chunk_text']) for row in rows])
            reopened=KnowledgeGraph(db)
            stored=reopened.stored_candidates()
            recalled_candidates=reopened.recall_candidates(r['question'],limit=100)
            assert all(c['reasoning_admission'] is False for c in recalled_candidates)
            recalled=reopened.neighborhood(r['question'],limit=100)
            persisted.append(dict(id=i,candidates=len(stored),gold_candidates=sum(c['source']['document_id'] in gold_ids for c in stored),gold_candidate_recalled=sum(c['source']['document_id'] in gold_ids for c in recalled_candidates),gold_recalled=sum(f.document_id in gold_ids for f in recalled)))
        graph=[asdict(f) for group in facts for f in group]
        predicates=prepared.facts
        audit.append(dict(id=i,question=r["question"],answer=r["answer"],
            supporting_sentences=[dict(row,title=titles[int(row["document_id"].split(":")[0])]) for row in rows if row["document_id"] in gold_ids],
            graph=graph,inference=predicates,
            graph_gold=sum(f["document_id"] in gold_ids for f in graph),
            inference_gold=sum(f["source"]["document_id"] in gold_ids for f in predicates)))
        out.append(dict(id=i,graph_facts=sum(map(len,facts)),inference_facts=len(prepared.facts),support_documents_with_any_inference_fact=len(covered&gold),support_documents=len(gold),elapsed_ms=(time.perf_counter()-start)*1000))
    (root/"results/engine-coverage.json").write_text(json.dumps(out,indent=2))
    (root/"results/relationship-audit.json").write_text(json.dumps(audit,indent=2))
    summary=dict(graph_relations=dict(Counter(f["relation"] for a in audit for f in a["graph"])),
        inference_relations=dict(Counter(f["relation"] for a in audit for f in a["inference"])),
        graph_gold_relations=dict(Counter(f["relation"] for a in audit for f in a["graph"] if f["document_id"] in {s["document_id"] for s in a["supporting_sentences"]})),
        inference_gold_relations=dict(Counter(f["relation"] for a in audit for f in a["inference"] if f["source"]["document_id"] in {s["document_id"] for s in a["supporting_sentences"]})),
        questions_graph_gold=sum(a["graph_gold"]>0 for a in audit),
        questions_inference_gold=sum(a["inference_gold"]>0 for a in audit),
        support_sentences=sum(len(a["supporting_sentences"]) for a in audit))
    # Fixed sample order, not selected by extractor success.
    for a in audit[:12]:
        gold_ids={s["document_id"] for s in a["supporting_sentences"]}
        print("SOURCE_AUDIT="+json.dumps(dict(id=a["id"],question=a["question"],answer=a["answer"],
            sentences=a["supporting_sentences"],
            graph=[f for f in a["graph"] if f["document_id"] in gold_ids],
            inference=[f for f in a["inference"] if f["source"]["document_id"] in gold_ids])))
    print("DATASET_IDENTITY="+json.dumps(dict(sha256=manifest["dataset_sha256"],revision=(root/"revision.txt").read_text().strip(),ids=manifest["ids"])))
    print("RELATIONSHIP_AUDIT="+json.dumps(summary))
    (root/'results/persisted-graph.json').write_text(json.dumps(persisted,indent=2))
    print('PERSISTED_GRAPH='+json.dumps(dict(questions=len(persisted),candidate_coverage=sum(x['gold_candidates']>0 for x in persisted),candidate_retrieval_coverage=sum(x['gold_candidate_recalled']>0 for x in persisted),retrieval_coverage=sum(x['gold_recalled']>0 for x in persisted))))
    print("ENGINE_COVERAGE="+json.dumps(out))
if __name__=="__main__":main()

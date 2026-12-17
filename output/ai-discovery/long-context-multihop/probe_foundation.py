"""Frozen HotpotQA graph + real checkpoint retrieval ablation, not answer accuracy.

Use the same 100 IDs, checkpoint, sentence pool and top-k for all four modes.
No gold data influences ranking. B2/F1/F2/F3 differ only by seed use.
No spaCy/open-provider use in this isolated ablation; the legacy probe retains it.
"""
import hashlib,json,os,tempfile,time
from pathlib import Path
import numpy as np
import pyarrow.parquet as pq
from cpu_llm.retrieval import VectorPrismIndex, default_checkpoint
from cpu_llm.eligible_retrieval import rank_eligible
from cpu_llm.knowledge_graph import KnowledgeGraph,extract_facts
from cpu_llm.foundation_store import bundled_foundation
from cpu_llm.semantic_foundation import interpret
from cpu_llm.prompt_intent import route_prompt

def main():
    os.environ.pop("RESEARCH_SPACY_MODEL",None)
    root=Path("build/hotpot-return"); manifest=json.loads((root/"results/manifest.json").read_text())
    assert hashlib.sha256((root/"data.parquet").read_bytes()).hexdigest()==manifest["dataset_sha256"]
    lookup={r["id"]:r for r in pq.read_table(root/"data.parquet").to_pylist()}
    store=bundled_foundation()
    modes={"B2":(False,False),"F1":(True,False),"F2":(False,True),"F3":(True,True)}
    output=[]
    with tempfile.TemporaryDirectory() as tmp:
        checkpoint=default_checkpoint()
        index=VectorPrismIndex(checkpoint,Path(tmp)/"vectors.npz",backend="memory")
        for qid in manifest["ids"]:
            r=lookup[qid]; q=r["question"]
            titles=r["context"]["title"]; sentences=r["context"]["sentences"]
            chunks=[(f"{j}:{k}",text) for j,lines in enumerate(sentences) for k,text in enumerate(lines)]
            gold={f"{j}:{k}" for title,k in zip(r["supporting_facts"]["title"],r["supporting_facts"]["sent_id"]) for j,t in enumerate(titles) if title==t}
            start=time.perf_counter()
            vectors=[]
            for n in range(0,len(chunks),32):
                vectors.extend(index.pipeline.encode_texts([s for _,s in chunks[n:n+32]]))
            rows=[dict(document_id=doc,chunk_text=text,tensor_1024d=vec) for (doc,text),vec in zip(chunks,vectors,strict=True)]
            query=index.encode_query(q)
            def ranked(text,vector):
                weights,_=index.engine.classifier.classify(text)
                return rank_eligible(rows,vector,flags=index.pipeline.enabled_channels,weights=weights,
                    causal_matrix=index.engine.causal_matrix,top_k=len(rows))
            dense=[r["document_id"] for r in ranked(q,query)]
            profile=interpret(q,store)
            extra=[]
            if profile["variants"]:
                variant=profile["variants"][0]
                extra=[r["document_id"] for r in ranked(variant,index.encode_query(variant))][:5]
            record=dict(id=qid,gold_count=len(gold),modes={})
            for mode,(ingest,query_on) in modes.items():
                kg=KnowledgeGraph(Path(tmp)/f"{mode}.sqlite",foundation=store if ingest else None)
                kg.replace(chunks,prefix=None)
                intent=route_prompt(q,foundation=store if query_on else None)
                # Same candidate budget and original-query floor across modes.
                typed=[]
                if query_on:
                    for req in [profile["requested"],*profile["lookups"][:4]]:
                        typed.extend(kg.foundation_neighborhood(req,limit=6))
                graph=kg.neighborhood(q,intent=intent,limit=24)
                graph_ids=list(dict.fromkeys(f.document_id for f in [*typed,*graph]))
                selected=list(dict.fromkeys([*dense[:5],*graph_ids,*(extra if query_on else []),*dense]))[:10]
                gold_rel={doc for doc,text in chunks if doc in gold and extract_facts(doc,text,foundation=store if ingest else None)}
                record["modes"][mode]=dict(support_recall=len(gold.intersection(selected))/max(1,len(gold)),
                    complete=gold<=set(selected),support_relation_sentences=len(gold_rel),
                    selected=selected,graph_support=len(gold.intersection(graph_ids)))
                (Path(tmp)/f"{mode}.sqlite").unlink()
            record["elapsed_ms"]=(time.perf_counter()-start)*1000
            output.append(record)
            if len(output)%10==0: print("SFG_PROGRESS",len(output),flush=True)
        summary={m:dict(questions=len(output),mean_support_recall=sum(x["modes"][m]["support_recall"] for x in output)/len(output),
                      complete=sum(x["modes"][m]["complete"] for x in output),
                      support_relation_sentences=sum(x["modes"][m]["support_relation_sentences"] for x in output),
                      graph_support=sum(x["modes"][m]["graph_support"] for x in output)) for m in modes}
        result=dict(schema="sfg-hotpot-ablation-v1",dataset_sha256=manifest["dataset_sha256"],ids=manifest["ids"],
                    checkpoint_sha256=hashlib.sha256(checkpoint.read_bytes()).hexdigest(),
                    foundation_release=store.release,summary=summary,rows=output,
                    caveat="Sentence retrieval/coverage only; no answer accuracy or proof claim.")
        (root/"results/foundation-ablation.json").write_text(json.dumps(result,indent=2))
        print("FOUNDATION_ABLATION="+json.dumps(summary),flush=True)
if __name__=="__main__":
    main()

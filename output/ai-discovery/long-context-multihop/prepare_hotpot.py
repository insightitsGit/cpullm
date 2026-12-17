"""Freeze disjoint evaluation IDs before scoring retrieval; no gold in ranking."""
import argparse,hashlib,json,random,re,math
from collections import Counter
from pathlib import Path
import pyarrow.parquet as pq

def terms(s): return re.findall(r"\w+",s.casefold())
def rank(question,docs,method):
    counts=[Counter(terms(d)) for d in docs]
    avg=max(1,sum(map(lambda c:sum(c.values()),counts))/len(counts))
    scores=[0.0]*len(docs)
    for t in sorted(set(terms(question))):
        df=sum(t in c for c in counts)
        for i,c in enumerate(counts):
            if method=="bm25":
                scores[i]+=math.log1p((len(docs)-df+.5)/(df+.5))*2.2*c[t]/(c[t]+1.2*(.25+.75*sum(c.values())/avg))
            else: scores[i]+=c[t]*math.log((1+len(docs))/(1+df))
    return sorted(range(len(docs)),key=lambda i:(-scores[i],i))

def freeze(data,excluded,n=100):
    eligible=sorted((r for r in data if r["id"] not in excluded),key=lambda r:r["id"])
    if len(eligible)<n: raise ValueError("Insufficient fresh cases")
    return [r["id"] for r in random.Random(20261210).sample(eligible,n)]

def evaluate(data,ids):
    lookup={r["id"]:r for r in data}
    results=[]
    for i in ids:
        r=lookup[i]; titles=r["context"]["title"]; lines=r["context"]["sentences"]
        docs=[t+": "+" ".join(s) for t,s in zip(titles,lines)]
        gold=set(r["supporting_facts"]["title"])
        if not gold or not gold<=set(titles): raise ValueError("Invalid support")
        for method in ("bm25","lexical_tfidf_sum"):
            order=rank(r["question"],docs,method)
            for k in (2,5,10):
                selected=[titles[j] for j in order[:k]]
                results.append(dict(id=i,method=method,k=k,selected=selected,complete=gold<=set(selected),recall=len(gold&set(selected))/len(gold),words=sum(len(terms(docs[j])) for j in order[:k])))
    return results

def main():
    p=argparse.ArgumentParser();p.add_argument("--data",type=Path,required=True);p.add_argument("--out",type=Path,required=True);p.add_argument("--items",type=int,default=100);a=p.parse_args()
    prior=Path(__file__).resolve().parent.parent/"long-context"
    excluded=set(); archives=[]
    for f in sorted(prior.glob("hotpotqa*.json")):
        obj=json.loads(f.read_text())
        if isinstance(obj,dict) and isinstance(obj.get("rows"),list):
            excluded.update(r["id"] for r in obj["rows"] if "id" in r);archives.append(f.name)
    if not excluded: raise ValueError("Prior evaluation exclusions unavailable")
    data=pq.read_table(a.data).to_pylist()
    ids=freeze(data,excluded,a.items)
    a.out.mkdir(parents=True,exist_ok=True)
    manifest=dict(seed=20261210,dataset_sha256=hashlib.sha256(a.data.read_bytes()).hexdigest(),excluded_count=len(excluded),archives=archives,ids=ids)
    (a.out/"manifest.json").write_text(json.dumps(manifest,indent=2))
    rows=evaluate(data,ids)
    (a.out/"lexical-results.json").write_text(json.dumps(rows,indent=2))
    for method in ("bm25","lexical_tfidf_sum"):
        for k in (2,5,10):
            group=[r for r in rows if r["method"]==method and r["k"]==k]
            print(method,k,sum(r["complete"] for r in group),len(group),flush=True)
if __name__=="__main__": main()

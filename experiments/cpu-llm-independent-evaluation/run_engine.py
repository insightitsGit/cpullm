"""run_engine.py <run-id> [shard/nshards]: ingest the frozen corpus, ask the cases, append raw results."""
import json,sys,time,resource
from cpu_llm.pipeline import Appliance
from cpu_llm.documents import SourceDocument
def slim(a):
    r=a.get('reply') or {}
    return dict(status=a.get('answer_status'),text=r.get('text'),evidence=a.get('answer_evidence') or [],outcome=(a.get('judgment') or {}).get('outcome'),query=r.get('query'),message=a.get('message'),original=a.get('original_message'),typos=a.get('typos'))
def main():
    run=sys.argv[1];i,n=map(int,(sys.argv[2] if len(sys.argv)>2 else '0/1').split('/'))
    corpus=json.load(open('corpus.json'));cases=json.load(open('cases.json'))[i::n]
    with open(f'raw/{run}_{i}.jsonl','w') as f:
        t=time.time()
        with Appliance(namespace=f'ev_{run}_{i}',state_dir=f'state/state_{run}_{i}') as app:
            t1=time.time()
            for d in corpus: app.ingest(SourceDocument(name=d['name'],paragraphs=tuple(d['paragraphs'])))
            meta=dict(startup_s=t1-t,ingest_s=time.time()-t1,docs=len(corpus))
            for c in cases:
                t=time.time()
                try:o=slim(app.ask(c['q'],strict_evidence=c['mode']=='strict'))
                except Exception as e:o=dict(status='EXCEPTION',text=repr(e)[:500],evidence=[])
                f.write(json.dumps(dict(id=c['id'],s=time.time()-t,**o),default=str,ensure_ascii=False)+'\n');f.flush()
        meta['rss_mb']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024
        json.dump(meta,open(f'raw/{run}_{i}.meta.json','w'))
if __name__=='__main__':main()

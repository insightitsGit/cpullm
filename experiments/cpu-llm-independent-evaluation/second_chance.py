"""Exploratory, written after run r1: other documented routes on the same corpus. Not part of the 60-case score."""
import json,time
from cpu_llm.pipeline import Appliance
from cpu_llm.documents import SourceDocument
def main():
    corpus=json.load(open('corpus.json'));C=json.load(open('cases.json'));out=[]
    with Appliance(namespace='ev_second',state_dir='state/state_second') as app:
        for d in corpus: app.ingest(SourceDocument(name=d['name'],paragraphs=tuple(d['paragraphs'])))
        def go(tag,q,**k):
            t=time.time()
            try:a=app.ask(q,**k)
            except Exception as e:a=dict(answer_status='EXCEPTION',reply=dict(text=repr(e)))
            out.append(dict(tag=tag,q=q,s=time.time()-t,status=a.get('answer_status'),text=(a.get('reply') or {}).get('text'),evidence=a.get('answer_evidence'),frontier=a.get('frontier'),document=a.get('document')))
        for c in C:
            if c['cat']=='A': go('deep:'+c['id'],c['q'],deep=True)
            if c['cat']=='F': go('noprefix:'+c['id'],c['q'].replace('Cite the source: ','').replace('Cite the source','Which study is there').capitalize())
        go('report','Write a detailed report about resting-state functional connectivity in aphasia.')
        go('report2','Write a detailed report about lesion volume and aphasia severity.')
        go('research','Research resting-state functional connectivity')
        go('summary','Summarize the Aphasia Recovery Cohort.')
        go('frontier','Frontier: functional connectivity.',frontier={'screen':True})
        go('frontier2','Frontier: aphasia severity.',frontier={'screen':True})
        go('hyp','Check this hypothesis: resting-state functional connectivity improves prediction of aphasia severity beyond lesion volume.')
    json.dump(out,open('raw/second_chance.json','w'),indent=1,default=str,ensure_ascii=False)
if __name__=='__main__':main()

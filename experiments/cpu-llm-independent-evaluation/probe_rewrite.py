"""Is a correctly spelled question silently changed into a different one? Only the look-alike term is in the source."""
import json
from cpu_llm.pipeline import Appliance
from cpu_llm.documents import SourceDocument
# (asked term, look-alike term present in the source)
PAIRS=[('height','weight'),('hypertension','hypotension'),('hyperglycemia','hypoglycemia'),('afferent count','efferent count'),('abduction','adduction'),('dysphagia','dysphasia'),('intercortical coherence','intracortical coherence'),('perfusion','effusion'),('mode','node'),('recall','recoil'),('hyperactivation','hypoactivation'),('ileum length','ilium length')]
FULL=[('height','weight'),('hypertension','hypotension'),('dysphagia','dysphasia')]
def main():
    out=[]
    with Appliance(namespace='ev_probe',state_dir='state/state_probe') as app:
        app.ingest(SourceDocument(name='probe',paragraphs=tuple(f'The {b} of the Quill{chr(97+i)}n sample is {11+i} units.' for i,(a,b) in enumerate(PAIRS))))
        for i,(a,b) in enumerate(PAIRS):
            for strict in (False,True):
                r=app.ask(f'What is the {a} of the Quill{chr(97+i)}n sample?',strict_evidence=strict);rep=r.get('reply') or {}
                out.append(dict(asked=a,in_source=b,strict=strict,status=r.get('answer_status'),query_used=rep.get('query') or r.get('message'),original=r.get('original_message'),typos=r.get('typos'),text=rep.get('text')))
                print(json.dumps(out[-1],default=str,ensure_ascii=False))
    json.dump(out,open('raw/probe_rewrite.json','w'),indent=1,default=str)
if __name__=='__main__':main()

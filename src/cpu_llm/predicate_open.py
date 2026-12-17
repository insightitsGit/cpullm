"""Open dependency candidates; never automatic reasoning admission."""
import hashlib,time
from collections import Counter
from cpu_llm.predicate_nlp import PREDICATES,_UNSAFE

def open_provider(nlp, *, open_vocab=True, all_clauses=True, diagnostics=None, inherit=False):
    stats=diagnostics if diagnostics is not None else Counter()
    def extract(rows, *, timeout):
        deadline=time.monotonic()+timeout
        output=[]
        for row in rows:
            if time.monotonic()>deadline: raise TimeoutError()
            body=row["chunk_text"]
            doc=nlp(body)
            chunks={c.root.i:c.text for c in doc.noun_chunks}
            for ent in doc.ents:
                chunks[ent.root.i]=ent.text
            for sent in doc.sents:
                stats["sentences"]+=1
                if _UNSAFE.search(sent.text):
                    stats["unsafe_sentence"]+=1
                    continue
                for v in (sent if all_clauses else [sent.root]):
                    if v.pos_!="VERB": continue
                    stats["verbs"]+=1
                    lemma=v.lemma_.lower()
                    rel=PREDICATES.get(lemma)
                    if rel is None:
                        stats["unknown_lemma"]+=1
                        if not open_vocab: continue
                        rel=lemma
                    children=list(v.children)
                    subjects=[t for t in children if t.dep_=="nsubj"]
                    objects=[t for t in children if t.dep_ in {"dobj","attr"}]
                    passive=[t for t in children if t.dep_=="nsubjpass"]
                    agents=[t for a in children if a.dep_=="agent" for t in a.children if t.dep_=="pobj"]
                    if agents:
                        if not passive and v.dep_=="acl" and v.head.pos_ in {"NOUN","PROPN"}: passive=[v.head]
                        if not passive and v.dep_=="conj" and v.head.dep_=="acl": passive=[v.head.head]
                        subjects,objects=agents,passive
                    elif not subjects and v.dep_=="relcl" and v.head.pos_ in {"NOUN","PROPN"}:
                        subjects=[v.head]
                    if inherit and not subjects and not agents and v.dep_ in {'conj','xcomp'} and v.head.pos_=='VERB':
                        # Only coordinated verbs inherit a subject; xcomp may be object-controlled.
                        if v.dep_=='conj':
                            subjects=[t for t in v.head.children if t.dep_=='nsubj']
                            if subjects: stats['inherited_subject']+=1
                    pairs=[(s,o,rel) for s in subjects for o in objects]
                    if not objects and not agents:
                        pairs.extend((s,o,rel+" "+p.lemma_.lower()) for s in subjects for p in children if p.dep_=="prep" for o in p.children if o.dep_=="pobj")
                    if not pairs: stats["missing_arguments"]+=1
                    for s,o,r in pairs:
                        if any(t.pos_=="PRON" or any(c.dep_=="conj" for c in t.children) for t in (s,o)):
                            stats["ambiguous_arguments"]+=1
                            continue
                        output.append(dict(subject=chunks.get(s.i,s.text),relation=r,object=chunks.get(o.i,o.text),polarity="unknown",qualifiers=["open_dependency_candidate"],source=dict(document_id=row["document_id"],start=sent.start_char,end=sent.end_char,text=sent.text,sha256=hashlib.sha256(body.encode()).hexdigest())))
                        stats["emitted"]+=1
                        if len(output)>5000: raise ValueError("candidate budget")
        return output
    return extract

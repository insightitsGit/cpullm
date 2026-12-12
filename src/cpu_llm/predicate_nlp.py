"""Optional local spaCy adapter; candidates only, never verified assertions."""
import hashlib
import re
from pathlib import Path
from types import MappingProxyType

PREDICATES=MappingProxyType({"write":"authored","author":"authored","found":"founded",
    "establish":"founded","direct":"directed","produce":"produced","acquire":"acquired",
    "marry":"married","invent":"invented","discover":"discovered"})
_UNSAFE=re.compile(r"\b(?:if|unless|may|might|could|would|should|allegedly|reportedly|not|never|former|formerly|said|claimed|denied)\b",re.I)

def make_spacy_provider(model_path):
    import spacy
    path=Path(model_path)
    if not path.is_dir():
        raise ValueError("Preinstalled model directory required")
    nlp=spacy.load(path)
    if not nlp.has_pipe("parser"):
        raise ValueError("Dependency parser required")
    return dependency_provider(nlp)

def dependency_provider(nlp):
    def extract(rows, *, timeout):
        import time
        deadline=time.monotonic()+timeout
        output=[]
        for row in rows:
            if time.monotonic()>deadline: raise TimeoutError()
            text=row["chunk_text"]
            doc=nlp(text)
            chunks={c.root.i:c.text for c in doc.noun_chunks}
            for sent in doc.sents:
                if time.monotonic()>deadline: raise TimeoutError()
                if _UNSAFE.search(sent.text): continue
                verb=sent.root
                relation=PREDICATES.get(verb.lemma_.lower())
                if relation is None or verb.pos_!="VERB": continue
                children=list(verb.children)
                subjects=[t for t in children if t.dep_=="nsubj"]
                objects=[t for t in children if t.dep_=="dobj"]
                if not subjects and not objects:
                    objects=[t for t in children if t.dep_=="nsubjpass"]
                    subjects=[t for a in children if a.dep_=="agent" for t in a.children if t.dep_=="pobj"]
                if len(subjects)!=1 or len(objects)!=1: continue
                s,o=subjects[0],objects[0]
                if any(t.pos_=="PRON" or any(c.dep_=="conj" for c in t.children) for t in (s,o)): continue
                output.append(dict(subject=chunks.get(s.i,s.text),relation=relation,
                    object=chunks.get(o.i,o.text),polarity="unknown",
                    qualifiers=["dependency_parse_candidate"],
                    source=dict(document_id=row["document_id"],start=sent.start_char,end=sent.end_char,
                        text=sent.text,sha256=hashlib.sha256(text.encode()).hexdigest())))
                if len(output)>5000: raise ValueError("Candidate budget")
        return output
    return extract

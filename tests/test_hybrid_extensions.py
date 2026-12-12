import json
import hashlib
import numpy as np
from cpu_llm.predicate_llm import make_llm_provider
from cpu_llm.predicate_vector import nominate
from cpu_llm.predicate_verify import verify_candidate
from cpu_llm.hybrid_predicates import extract_predicates
from cpu_llm.connection_channels import CHANNEL_SLICES
from vectorprism.tensor_contract import PSMTensorContract as C

def test_transport(monkeypatch):
    import cpu_llm.predicate_llm as mod
    rows=[dict(document_id="a",chunk_text="Nolan directed Inception.")]
    class Response:
        def __enter__(self): return self
        def __exit__(self,*a): pass
        def read(self,n):
            item=dict(subject="Nolan",relation="directed",object="Inception",document_id="a",quote=rows[0]["chunk_text"])
            return json.dumps(dict(choices=[dict(message=dict(content=json.dumps(dict(candidates=[item]))))])).encode()
    class Opener:
        def open(self,request,timeout): return Response()
    monkeypatch.setattr(mod,"build_opener",lambda *a:Opener())
    provider=make_llm_provider("https://example.invalid/v1/chat/completions","test")
    result=extract_predicates(rows,mode="hybrid",allow_llm=True,llm_provider=provider)
    c,=result["candidates"]
    assert verify_candidate(c,rows)
    c["object"]="Other Film"
    assert not verify_candidate(c,rows)

def test_vector_nomination():
    region=CHANNEL_SLICES["dense"]
    def encode(texts):
        result=[]
        for t in texts:
            v=np.zeros(C.TOTAL_DIM)
            v[region.start+(0 if t in {"directed","direct"} else 1)]=1
            result.append(v)
        return result
    r=nominate("directed",{"directed":"direct","authored":"write"},encode,threshold=.9)
    assert r["relation"]=="directed" and r["status"]=="unverified_candidate"

def test_negated_subspan_rejected():
    body="It is not true that Nolan directed Inception."
    quote="Nolan directed Inception."
    c=dict(subject="Nolan",relation="directed",object="Inception",source=dict(document_id="a",start=body.index(quote),end=len(body),text=quote,sha256=hashlib.sha256(body.encode()).hexdigest()))
    assert not verify_candidate(c,[dict(document_id="a",chunk_text=body)])

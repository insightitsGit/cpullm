import json
import time
import pytest
from cpu_llm.hybrid_predicates import extract_predicates
from cpu_llm.predicate_nlp import make_spacy_provider
from cpu_llm.predicate_verify import verify_candidate

CASES=[
("Ada North wrote Silver River.",("Ada North","authored","Silver River")),
("Mira West founded Cedar Labs.",("Mira West","founded","Cedar Labs")),
("Nolan directed Inception.",("Nolan","directed","Inception")),
("Inception was directed by Nolan.",("Nolan","directed","Inception")),
("Pine Works was founded by Sam Reed.",("Sam Reed","founded","Pine Works")),
("Jon Bell produced Blue Sky.",("Jon Bell","produced","Blue Sky")),
("Ada North did not write Silver River.",None),
("She founded Cedar Labs.",None),
("If Nolan directed Inception.",None),
("Mira West reportedly founded Cedar Labs.",None),
]

def test_development_comparison():
    import os
    path=os.environ.get("RESEARCH_SPACY_MODEL")
    if not path: pytest.skip("Preinstalled model required")
    local=make_spacy_provider(path)
    def unavailable(*a,**kw): raise TimeoutError()
    report={}
    for name,kwargs in [("python",{}),("python_nlp",dict(local_provider=local)),
                        ("hybrid_unavailable",dict(local_provider=local,mode="hybrid",allow_llm=True,llm_provider=unavailable))]:
        tp=fp=fn=verified_tp=verified_fp=0
        start=time.perf_counter()
        for i,(body,gold) in enumerate(CASES):
            rows=[dict(document_id=str(i),chunk_text=body)]
            result=extract_predicates(rows,**kwargs)
            pred={(c["subject"],c["relation"],c["object"]) for c in result["candidates"]}
            verified={(c["subject"],c["relation"],c["object"]) for c in result["candidates"] if verify_candidate(c,rows)}
            expected={gold} if gold else set()
            tp+=len(pred&expected); fp+=len(pred-expected); fn+=len(expected-pred)
            verified_tp+=len(verified&expected); verified_fp+=len(verified-expected)
        report[name]=dict(tp=tp,fp=fp,fn=fn,verified_tp=verified_tp,verified_fp=verified_fp,ms=(time.perf_counter()-start)*1000)
    print("HYBRID_DEVELOPMENT="+json.dumps(report,sort_keys=True))
    for key in ("tp","fp","fn","verified_tp","verified_fp"):
        assert report["python_nlp"][key]==report["hybrid_unavailable"][key]

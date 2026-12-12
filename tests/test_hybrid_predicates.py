import pytest
from cpu_llm.hybrid_predicates import extract_predicates
from cpu_llm.research_predicate_bridge import candidates

ROWS=[dict(document_id="public",chunk_text="Ada North wrote Silver River."),
      dict(document_id="secret",chunk_text="Mira West founded Cedar Labs.")]

def test_offline():
    def forbidden(*a,**kw):
        pytest.fail("offline invoked LLM")
    r=extract_predicates(ROWS,scope=["public"],llm_provider=forbidden,allow_llm=True)
    assert len(r["candidates"])==1
    assert r==extract_predicates(ROWS,scope=["public"])
    assert not r["semantic_verified"]

@pytest.mark.parametrize("mode",["hybrid","llm_assisted"])
def test_fallback(mode):
    baseline=extract_predicates(ROWS)["candidates"]
    def timeout(*a,**kw): raise TimeoutError()
    def invalid(*a,**kw): return [{"bad":True}]
    def error(*a,**kw): raise RuntimeError("private credential")
    for provider in (None,timeout,invalid,error):
        r=extract_predicates(ROWS,mode=mode,allow_llm=True,llm_provider=provider)
        assert r["fallback_used"] and r["candidates"]==baseline
        assert "private credential" not in str(r)

def test_provider_scope_and_status():
    def provider(rows,timeout):
        assert rows==ROWS[:1]
        c=candidates("public",rows[0]["chunk_text"])[0]
        c["status"]="verified"
        return [c]
    r=extract_predicates(ROWS,scope=["public"],mode="hybrid",allow_llm=True,llm_provider=provider)
    assert len(r["candidates"])==2
    assert all(c["status"]=="unverified_candidate" for c in r["candidates"])
    assert not r["fallback_used"]

def test_forgery_and_local_failure():
    def forged(rows,timeout):
        return candidates("secret",ROWS[1]["chunk_text"])
    r=extract_predicates(ROWS,scope=["public"],mode="hybrid",allow_llm=True,llm_provider=forged)
    assert r["fallback_used"] and len(r["candidates"])==1
    def bad_span(rows,timeout):
        c=candidates("public",ROWS[0]["chunk_text"])[0]
        c["source"]["end"]-=1
        return [c]
    r=extract_predicates(ROWS,scope=["public"],local_provider=bad_span)
    assert r["fallback_used"] and len(r["candidates"])==1
    assert extract_predicates(ROWS,scope=[])["candidates"]==[]

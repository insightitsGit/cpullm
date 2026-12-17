from cpu_llm.research_predicate_bridge import candidates, replay

def test_explicit_candidates():
    for text, relation in [
        ("Ada North wrote Silver River.", "authored"),
        ("Mira West founded Cedar Labs.", "founded"),
        ("Jon Bell was born in Lake City.", "born_in"),
        ("Sam Reed works for Pine Works.", "employed_by"),
    ]:
        fact, = candidates("dev", " "+text)
        assert fact["relation"] == relation
        assert fact["status"] == "unverified_candidate"
        assert replay(fact,"dev"," "+text)
        assert not replay(fact,"other"," "+text)
        assert not replay(fact,"dev",text)
        assert (" "+text)[fact["source"]["start"]:fact["source"]["end"]] == text

def test_reject_unsafe():
    for text in ["Ada North did not write Silver River.", "Ada North reportedly wrote Silver River.",
                 "If Ada North wrote Silver River.", "Ada North and Sam Reed founded Cedar Labs.",
                 "She founded Cedar Labs.", "Ada North wrote Silver River. Sam Reed wrote Blue Sky."]:
        assert candidates("dev",text)==[]

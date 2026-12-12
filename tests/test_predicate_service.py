from cpu_llm.predicate_service import analyze_predicates
from cpu_llm.research_predicate_bridge import candidates

def test_partition():
    rows=[dict(document_id="a",chunk_text="Ada North wrote Silver River.")]
    def provider(rows,timeout):
        c=candidates("a",rows[0]["chunk_text"])[0]
        c["object"]="Invented Book"
        return [c]
    result=analyze_predicates(rows,mode="hybrid",allow_llm=True,llm_provider=provider)
    assert len(result["source_supported"])==1
    assert len(result["unresolved"])==1
    assert result["unresolved"][0]["object"]=="Invented Book"
    assert not result["reasoning_admission"]
    assert not result["source_supported"][0]["world_truth_verified"]
    assert analyze_predicates(rows,scope=[])["source_supported"]==[]

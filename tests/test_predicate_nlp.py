import pytest
from cpu_llm.predicate_nlp import dependency_provider
from cpu_llm.hybrid_predicates import extract_predicates

def test_dependency_adapter():
    spacy=pytest.importorskip("spacy")
    from spacy.tokens import Doc
    vocab=spacy.blank("en").vocab
    def parse(text):
        return Doc(vocab,words=["Nolan","directed","Inception","."],spaces=[True,True,False,False],
            heads=[1,1,1,1],deps=["nsubj","ROOT","dobj","punct"],
            pos=["PROPN","VERB","PROPN","PUNCT"],lemmas=["Nolan","direct","Inception","."])
    rows=[dict(document_id="a",chunk_text="Nolan directed Inception.")]
    result=extract_predicates(rows,local_provider=dependency_provider(parse))
    c,=result["candidates"]
    assert (c["subject"],c["relation"],c["object"])==("Nolan","directed","Inception")
    assert c["status"]=="unverified_candidate"
    assert not result["fallback_used"]

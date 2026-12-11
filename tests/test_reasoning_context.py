import pytest
from cpu_llm.reasoning_context import ReasoningContext

def test_scope_and_budget():
    rows=[dict(document_id="a",chunk_text="Alpha is bigger than Beta."),
          dict(document_id="b",chunk_text="Beta is bigger than Gamma.")]
    context=ReasoningContext(rows=rows,scope=["a"],allowed_tools=["logical"],max_calls=2)
    assert context.available()==("logical",)
    with pytest.raises(PermissionError): context.call("metric")
    with pytest.raises(ValueError): context.call("logical",rows=rows)
    def ask(obj):
        return context.call("logical",request=dict(subject="Alpha",relation="bigger_than",object=obj))
    assert ask("Beta")["receipt"]["verdict"]=="ENTAILED_BY_RULES"
    assert ask("Gamma")["receipt"]["verdict"]=="INSUFFICIENT_SUPPORT"
    assert context.remaining==0
    with pytest.raises(RuntimeError): ask("Beta")

def test_structured_evidence():
    facts=[dict(id="1",document_id="a",subject="B",object="A",axis="x",delta=3,frame="room",unit="m")]
    context=ReasoningContext(facts=facts,scope=["a"],allowed_tools=["metric"])
    facts[0]["delta"]=9
    result=context.call("metric",subject="B",object_="A",axis="x",frame="room",unit="m")
    assert result["receipt"]["delta"]=="3"
    assert result["independent_certificate_verified"]

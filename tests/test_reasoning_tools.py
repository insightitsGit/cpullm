import pytest
from cpu_llm.reasoning_tools import invoke, list_tools

def test_registry():
    assert len(list_tools()) == 6
    with pytest.raises(KeyError): invoke("unknown")
    rows=[dict(document_id="a",chunk_text="Alpha is bigger than Beta.")]
    facts=[dict(id="1",subject="B",object="A",axis="x",delta=3,frame="room",unit="m"),
           dict(id="2",subject="B",object="A",axis="y",delta=4,frame="room",unit="m")]
    cases=[
        ("logical",dict(rows=rows,request=dict(subject="Alpha",relation="bigger_than",object="Beta"))),
        ("directional",dict(facts=[dict(id="1",subject="A",relation="left_of",object="B",frame="room")],subject="A",relation="left_of",object_="B",frame="room")),
        ("metric",dict(facts=facts,subject="B",object_="A",axis="x",frame="room",unit="m")),
        ("geometry",dict(facts=facts,subject="B",object_="A",frame="room",unit="m",dimension=2)),
        ("transform",dict(facts=[dict(id="1",source="A",target="B",rotation=[[1,0],[0,1]],translation=[2,3],unit="m")],point=[1,0],source="A",target="B",unit="m")),
        ("constraints",dict(operation="parallel",left=[[0,0],[1,1]],right=[[1,0],[2,1]],frame="room",unit="m")),
    ]
    for name,args in cases:
        result=invoke(name,**args)
        assert result["replay_verified"], name
        assert result==invoke(name,**args)
        if name=="metric": assert result["independent_certificate_verified"]

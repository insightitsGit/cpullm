import pytest
from cpu_llm.reasoning_context import ReasoningContext
from cpu_llm.reasoning_router import select_tool,route,INTENTS

def test_selection():
    for kind,tool in INTENTS.items():
        assert select_tool(dict(kind=kind,arguments={}))==dict(tool=tool,arguments={})
    assert select_tool(dict(kind="unknown",arguments={})) is None
    with pytest.raises(ValueError): select_tool(dict(kind="deduction",arguments={},tool="metric"))

def test_route():
    context=ReasoningContext(rows=[dict(document_id="a",chunk_text="Alpha is bigger than Beta.")],
                             allowed_tools=["logical"],max_calls=1)
    assert route(context,dict(kind="unknown",arguments={}))["status"]=="unsupported_intent"
    assert route(context,dict(kind="distance",arguments={}))["status"]=="tool_not_permitted"
    assert context.remaining==1
    r=route(context,dict(kind="deduction",arguments=dict(request=dict(subject="Alpha",relation="bigger_than",object="Beta"))))
    assert r["status"]=="executed"
    assert r["result"]["receipt"]["verdict"]=="ENTAILED_BY_RULES"
    assert context.remaining==0

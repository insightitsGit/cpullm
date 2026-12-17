import pytest
from cpu_llm.reasoning_context import ReasoningContext
from cpu_llm.reasoning_dispatch import dispatch, propose_relationships

def test_dispatch():
    rows=[dict(document_id="a",chunk_text="Alpha is bigger than Beta."),
          dict(document_id="b",chunk_text="Mira West founded Cedar Labs.")]
    context=ReasoningContext(rows=rows,scope=["a"],allowed_tools=["logical"])
    candidate,=propose_relationships(rows[1:])
    assert candidate["status"]=="unverified_candidate"
    request=dict(subject="Alpha",relation="bigger_than",object="Beta")
    result=dispatch(context,dict(tool="logical",arguments=dict(request=request)))
    assert result["receipt"]["verdict"]=="ENTAILED_BY_RULES"
    with pytest.raises(ValueError):
        dispatch(context,dict(tool="logical",arguments=dict(request=request,rows=[candidate])))
    with pytest.raises(PermissionError):
        dispatch(context,dict(tool="metric",arguments={}))
    with pytest.raises(ValueError):
        dispatch(context,dict(tool="logical",arguments={},evidence=[candidate]))

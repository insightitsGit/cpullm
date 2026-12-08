from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest

from cpu_llm.pipeline import _retrieve
from cpu_llm.query_rewrite import propose_query, retry_retrieval


@pytest.mark.parametrize("output", [
    '{"query":"shipping a gift from the UK to South Africa", "answer":"yes"}',
    '{"query":"Can I send 16 parcels abroad?"}',
    '{"query":"Can I send 15 parcels abroad?"}',
    '{"query":null}',
])
def test_invalid_or_meaning_changing_rewrites_are_rejected(output):
    assert propose_query(lambda *_: output, "Can I not send 15 parcels abroad?") is None


def test_rewriter_is_retrieval_only_and_retry_preserves_original_inputs():
    question = "What rules apply to gifts sent abroad from the UK to South Africa?"
    hint = "UK outbound gift shipment to South Africa"
    adapter = Mock(return_value='{"query":"UK outbound gift shipment to South Africa"}')
    app = SimpleNamespace(query_rewriter=adapter, guard=SimpleNamespace(
        check=lambda _: SimpleNamespace(decision="allow")
    ))
    options = {"caller": "test-scope", "as_of": 123}
    old = {"answer_status": "insufficient_evidence", "guard_decision": "allow"}
    answered = {"answer_status": "answered", "audit_passed": True, "answer_evidence": [{"document_id": "one"}]}
    dispatch = Mock(return_value=answered)
    response = retry_retrieval(app, dispatch, question, [], options, old)
    adapter.assert_called_once()
    assert "Do not answer" in adapter.call_args.args[0]
    assert adapter.call_args.args[1] == question
    dispatch.assert_called_once_with(app, question, [], {**options, "_retrieval_hint": hint})
    assert response["query_rewrite"]["status"] == "accepted"
    dispatch.return_value = {**answered, "audit_passed": False}
    assert retry_retrieval(app, dispatch, question, [], options, old)["answer_status"] == "insufficient_evidence"


def test_rewriter_bypasses_blocked_compound_stateful_and_ordinary_answers():
    adapter = Mock()
    app = SimpleNamespace(query_rewriter=adapter)
    dispatch = Mock()
    cases = (
        ({"answer_status": "answered"}, {}),
        ({"answer_status": "insufficient_evidence", "guard_decision": "block"}, {}),
        ({"answer_status": "insufficient_evidence", "guard_decision": "allow", "task_results": [{}]}, {}),
        ({"answer_status": "insufficient_evidence", "guard_decision": "allow"}, {"session_id": "session"}),
    )
    for old, options in cases:
        assert retry_retrieval(app, dispatch, "question", [], options, old) is old
    adapter.assert_not_called()
    dispatch.assert_not_called()


def test_native_retrieval_uses_variant_only_for_scoped_candidate_generation():
    calls = []
    question = "How are gifts sent abroad?"
    hint = "Rules for outgoing parcels"

    def search(text, allowed, **kwargs):
        calls.append((text, allowed, kwargs["as_of"]))
        return ([{"document_id": "policy-p0001", "chunk_text": "Outgoing parcels", "final_score": .75}]
                if text == hint else [])

    index = SimpleNamespace(encode_query=lambda _: np.zeros(1024), search_allowed=search, db=SimpleNamespace())
    app = SimpleNamespace(index=index, _turn={"allowed_sources": {"policy-p0001"}, "as_of": 123,
                                             "retrieval_hint": hint},
                          memory=SimpleNamespace(_nodes={}, _edges={}))
    state = _retrieve(app)({"message": question})
    assert calls == [(question, {"policy-p0001"}, 123), (hint, {"policy-p0001"}, 123)]
    assert state["passages"][0]["document_id"] == "policy-p0001"
    assert state["prompt_intent"]["dictionary"]["original"] == question

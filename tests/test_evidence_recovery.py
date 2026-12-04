import sys
from types import SimpleNamespace
from unittest.mock import Mock

from cpu_llm.evidence_recovery import recover_retrieval, validate_recovery


def test_recovery_accepts_only_audited_answer_and_preserves_request():
    app = SimpleNamespace(guard=Mock())
    app.guard.check.return_value.decision = "allow"
    app.query_rewriter = Mock(return_value='{"query":"local licensing eligibility"}')
    original = {"answer_status": "insufficient_evidence", "guard_decision": "allow"}
    options = {"as_of": 123, "caller": object()}
    request = "What licence is needed here today?"
    answer = {"answer_status": "answered", "audit_passed": True,
              "answer_evidence": [{"document_id": "one"}]}
    dispatch = Mock(side_effect=[{**answer, "audit_passed": False}, answer])
    config = validate_recovery({"timezone": "UTC", "location": "York", "model": True, "trace": True})
    result = recover_retrieval(app, dispatch, request, None, options, original, config)
    assert result["evidence_recovery"]["stop_reason"] == "verified_answer"
    assert [attempt["check"] for attempt in result["evidence_recovery"]["attempts"]] == [
        "declared_timezone", "declared_location",
    ]
    for call in dispatch.call_args_list:
        assert call.args[1] == request
        assert {key: call.args[3][key] for key in options} == options
    app.query_rewriter.assert_not_called()
    steps = result["evidence_recovery"]["steps"]
    assert [step["audit_passed"] for step in steps] == [False, True]
    assert steps[1]["hint"].endswith("York")
    assert steps[1]["citation_ids"] == ["one"]


def test_recovery_respects_budget_and_does_not_promote_model_reply(monkeypatch):
    monkeypatch.setattr("cpu_llm.evidence_recovery._ranked_keyphrases", lambda _: ())
    app = SimpleNamespace(guard=Mock(), query_rewriter=Mock(return_value='{"decision":"yes"}'))
    app.guard.check.return_value.decision = "allow"
    dispatch = Mock()
    original = {"answer_status": "insufficient_evidence", "guard_decision": "allow"}
    result = recover_retrieval(app, dispatch, "Does this need a permit?", None, {}, original,
                               validate_recovery({"model": True, "trace": True}))
    assert result["answer_status"] == "insufficient_evidence"
    assert result["evidence_recovery"]["stop_reason"] == "no_new_inputs"
    dispatch.assert_not_called()
    app.query_rewriter.assert_called_once()
    assert result["evidence_recovery"]["steps"][-1]["outcome"] == "no_usable_hint"


def test_yake_hint_includes_topic_and_item(monkeypatch):
    from cpu_llm.evidence_recovery import _keyphrase_hint

    extract = Mock(return_value=[("mother claim back", 0.1), ("back the VAT", 0.2),
                                 ("VAT paid", 0.2), ("mobility vehicle", 0.3)])
    monkeypatch.setitem(sys.modules, "yake", SimpleNamespace(
        KeywordExtractor=Mock(return_value=SimpleNamespace(extract_keywords=extract))))
    assert _keyphrase_hint("Can my mother reclaim VAT? She paid by card.") == (
        "mother claim back the VAT paid mobility vehicle"
    )
    extract.assert_called_once_with("Can my mother reclaim VAT")


def test_independent_keyphrases_are_an_opt_in_retry(monkeypatch):
    from cpu_llm import evidence_recovery

    monkeypatch.setattr(evidence_recovery, "_ranked_keyphrases", lambda _: ("VAT", "mobility vehicle"))
    app = SimpleNamespace(guard=Mock())
    app.guard.check.return_value.decision = "allow"
    request = "Can I claim back VAT on this mobility vehicle?"
    initial = {"answer_status": "insufficient_evidence", "guard_decision": "allow"}
    dispatch = Mock(return_value=initial)
    for enabled in (False, True):
        dispatch.reset_mock()
        config = validate_recovery({"keyphrase_connections": enabled, "trace": True})
        result = recover_retrieval(app, dispatch, request, None, {"as_of": 42}, initial, config)
        grouped = [call for call in dispatch.call_args_list
                   if isinstance(call.args[3]["_retrieval_hint"], tuple)]
        assert bool(grouped) is enabled
        if enabled:
            assert grouped[0].args[1] == request
            assert grouped[0].args[3]["as_of"] == 42
            assert result["evidence_recovery"]["steps"][-1]["hints"] == [
                "claim back", "VAT", "mobility vehicle",
            ]


def test_refinement_uses_new_passages_then_stops(monkeypatch):
    import json
    from cpu_llm import evidence_recovery

    monkeypatch.setattr(evidence_recovery, "_ranked_keyphrases", lambda _: ())
    provider = Mock(side_effect=[r'{"query":null}', r'{"query":"first hint"}',
                                 r'{"query":"second hint"}'])
    app = SimpleNamespace(query_rewriter=provider, guard=Mock())
    app.guard.check.return_value.decision = "allow"
    initial = {"answer_status": "insufficient_evidence", "guard_decision": "allow",
               "passages": [{"document_id": "one", "chunk_text": "First source"}]}
    updated = {**initial, "passages": [{"document_id": "two", "chunk_text": "New source"}]}
    dispatch = Mock(return_value=updated)
    result = recover_retrieval(app, dispatch, "Does this need a permit?", None, {}, initial,
                               validate_recovery({"model": True, "evidence_refinement": True, "trace": True}))
    assert dispatch.call_count == 2
    payload = json.loads(provider.call_args.args[1])
    assert [row["chunk_id"] for row in payload["retrieved_evidence"]] == ["two", "one"]
    assert result["evidence_recovery"]["steps"][-1]["outcome"] == "no_new_evidence"
    assert result["answer_status"] == "insufficient_evidence"

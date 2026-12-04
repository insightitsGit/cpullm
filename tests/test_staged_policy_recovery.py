from types import SimpleNamespace
from unittest.mock import Mock

from cpu_llm.evidence_recovery import validate_recovery
from cpu_llm.staged_policy_recovery import run_staged_recovery


def test_chorus_recovery_feeds_first_pass_evidence_into_second_pass(monkeypatch):
    import cpu_llm.staged_policy_recovery as module

    initial = {"guard_decision": "allow", "answer_status": "insufficient_evidence"}
    first = {**initial, "recursive_retrieval": {"returned_evidence": [
        {"chunk_id": "one", "excerpt": "The court appoints the replacement."},
    ]}}
    second = {**initial, "recursive_retrieval": {"stop_reason": "no_new_evidence"}}
    recurse = Mock(side_effect=[first, second])
    monkeypatch.setattr(module, "recover_retrieval", Mock(return_value=initial))
    monkeypatch.setattr(module, "run_recursive_retrieval", recurse)
    result = run_staged_recovery(SimpleNamespace(), Mock(), "Can I hand it over?", {}, initial,
                                 validate_recovery({"staged": True, "model": True}))
    assert result["staged_recovery"]["expanded_between_passes"]
    calls = recurse.call_args_list
    assert calls[0].args[5]["model"] is False
    assert calls[0].kwargs["retained_hits"] is calls[1].kwargs["retained_hits"]
    assert calls[1].kwargs["expanded"]["payload"]["retrieved_passages"][0]["chunk_id"] == "one"
    assert [row["stage"] for row in result["staged_recovery"]["stages"]] == [
        "normal_answer", "recovery", "recursive_first", "expand", "reviewed_logic", "recursive_second",
    ]
    assert result["staged_recovery"]["stages"][3]["chunk_ids"] == ["one"]


def test_chorus_recovery_stops_before_expansion_after_a_verified_answer(monkeypatch):
    import cpu_llm.staged_policy_recovery as module

    initial = {"guard_decision": "allow", "answer_status": "insufficient_evidence"}
    answer = {"answer_status": "answered", "audit_passed": True}
    monkeypatch.setattr(module, "recover_retrieval", Mock(return_value=answer))
    recurse = Mock()
    monkeypatch.setattr(module, "run_recursive_retrieval", recurse)
    result = run_staged_recovery(SimpleNamespace(), Mock(), "Can I hand it over?", {}, initial,
                                 validate_recovery({"staged": True}))
    assert result["answer_status"] == "answered"
    assert not result["staged_recovery"]["expanded_between_passes"]
    recurse.assert_not_called()


def test_reviewed_logic_runs_after_expansion_and_preserves_partial(monkeypatch):
    import cpu_llm.staged_policy_recovery as module

    initial = {"guard_decision": "allow", "answer_status": "insufficient_evidence"}
    first = {**initial, "recursive_retrieval": {"returned_evidence": [
        {"chunk_id": "one", "excerpt": "An approved excerpt."},
    ]}}
    partial = {**first, "answer_status": "partial", "reviewed_claims": [
        {"id": "one", "status": "derived_inference"},
    ]}
    monkeypatch.setattr(module, "recover_retrieval", Mock(return_value=initial))
    monkeypatch.setattr(module, "run_recursive_retrieval", Mock(side_effect=[first, first]))
    evaluate = Mock(side_effect=[partial, first])
    monkeypatch.setattr(module, "resolve_blueprint_claims", evaluate)
    result = run_staged_recovery(SimpleNamespace(), Mock(), "Can I transfer this?", {}, initial,
                                 validate_recovery({"staged": True, "reviewed_plans": [{"id": "one"}]}))
    assert result["answer_status"] == "partial"
    assert evaluate.call_args_list[0].kwargs["expanded"]["payload"]["retrieved_passages"][0]["chunk_id"] == "one"
    assert result["staged_recovery"]["stages"][4]["status"] == "partial"

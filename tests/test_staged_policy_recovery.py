from types import SimpleNamespace
from unittest.mock import Mock

from cpu_llm.evidence_recovery import validate_recovery
from cpu_llm.staged_policy_recovery import run_staged_recovery


def test_existing_partial_keeps_verified_answer_and_asks_for_applicability():
    proof = {"document_id": "court", "quote": "You cannot hand over management."}
    initial = {
        "guard_decision": "allow", "answer_status": "partial", "answer_evidence": [proof],
        "reply": {"text": proof["quote"]},
        "policy_gaps": [{"kind": "case_fact", "claim_id": "appointment", "unknown_facts": ["appointed"],
                         "branch_witnesses": {"appointed": [{"decision": "insufficient"}, {"decision": "allow"}]}}],
    }
    dispatch = Mock()
    result = run_staged_recovery(SimpleNamespace(), dispatch, "Can my brother take over?", {}, initial,
                                 validate_recovery({"staged": True, "reviewed_plans": [{
                                     "id": "appointment", "fact_questions": {"appointed": "Has the court appointed your brother?"},
                                 }]}))
    assert result["answer_status"] == "partial"
    assert result["answer_evidence"] == [proof]
    assert result["reply"]["text"] == proof["quote"] + "\nHas the court appointed your brother?"
    dispatch.assert_not_called()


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
        "normal_answer", "recovery", "recursive_first", "expand", "reviewed_logic",
        "boolean_branches", "typed_rule_links", "expand_partial", "recursive_second", "clarify",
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
        {"id": "one", "status": "derived_inference", "text": "The court can appoint a replacement.",
         "policy": {"decision": "allow"}, "answer_evidence": [
             {"document_id": "one", "quote": "An approved excerpt."},
         ]},
    ]}
    monkeypatch.setattr(module, "recover_retrieval", Mock(return_value=initial))
    recursive = Mock(side_effect=[first, first])
    monkeypatch.setattr(module, "run_recursive_retrieval", recursive)
    evaluate = Mock(side_effect=[partial, first])
    monkeypatch.setattr(module, "resolve_blueprint_claims", evaluate)
    result = run_staged_recovery(SimpleNamespace(), Mock(), "Can I transfer this?", {}, initial,
                                 validate_recovery({"staged": True, "reviewed_plans": [{"id": "one"}]}))
    assert result["answer_status"] == "partial"
    assert evaluate.call_args_list[0].kwargs["expanded"]["payload"]["retrieved_passages"][0]["chunk_id"] == "one"
    assert result["staged_recovery"]["stages"][4]["status"] == "partial"
    second_payload = recursive.call_args.kwargs["expanded"]["payload"]
    assert second_payload["verified_partial"][0]["verified_statement"] == "The court can appoint a replacement."
    assert second_payload["original_request"] == "Can I transfer this?"


def test_linked_evidence_is_carried_to_the_second_pass(monkeypatch):
    import cpu_llm.staged_policy_recovery as module

    initial = {"guard_decision": "allow", "answer_status": "insufficient_evidence"}
    reviewed = {**initial, "reviewed_claims": [
        {"id": "appointment", "status": "insufficient_evidence", "text": "Missing procedure."},
    ]}
    monkeypatch.setattr(module, "recover_retrieval", Mock(return_value=initial))
    recurse = Mock(return_value=initial)
    monkeypatch.setattr(module, "run_recursive_retrieval", recurse)
    monkeypatch.setattr(module, "resolve_blueprint_claims", Mock(return_value=reviewed))
    linked = Mock(return_value={
        "publication": {"approval_sha256": "a" * 64},
        "expansions": [{"to": "application", "relation": "requires"}],
        "evidence": {"application": [{"document_id": "doc-2", "quote": "Apply to manage the account."}]},
    })
    plan = {"id": "appointment", "source": "doc", "topic": "appointment",
            "effective_on": "2026-12-04", "approval_sha256": "a" * 64}
    config = validate_recovery({"staged": True, "typed_rule_links": True, "reviewed_plans": [plan]})
    app = SimpleNamespace(retrieve_policy_rules=linked)
    result = run_staged_recovery(app, Mock(), "Can I take over?", {"as_of": 17}, initial, config)
    assert linked.call_args.kwargs["as_of"] == 17
    assert linked.call_args.kwargs["relations"] == {"requires", "overrides", "has_exception", "applies_to"}
    assert recurse.call_args.kwargs["expanded"]["payload"]["retrieved_passages"] == [
        {"chunk_id": "doc-2", "excerpt": "Apply to manage the account."},
    ]
    stage = next(row for row in result["staged_recovery"]["stages"] if row["stage"] == "typed_rule_links")
    assert stage["status"] == "linked_evidence"

import json
import asyncio
from unittest.mock import Mock

from cpu_llm.expanded_policy_prompt import assemble_expanded_policy_prompt
from cpu_llm.expanded_policy_fallback import suggest_expanded_policy_answer
from cpu_llm.pipeline import Appliance
from cpu_llm.policy_deliberation import deliberate_expanded_policy


def test_expanded_prompt_keeps_retry_evidence_and_unresolved_facts():
    app = object.__new__(Appliance)
    question = "I am planning to transfer the role. Is this allowed?"
    app.answer_reviewed_blueprint = Mock(return_value={
        "answer_status": "partial", "guard_decision": "allow",
        "passages": [{"document_id": "policy-1", "chunk_text": "Direct transfer is prohibited."}],
        "recursive_retrieval": {"stop_reason": "no_new_evidence", "returned_evidence": [
            {"chunk_id": "policy-2", "excerpt": "Only the court can appoint a replacement."},
        ]},
        "reviewed_claims": [{"id": "appointment", "status": "needs_clarification",
                             "policy": {"facts": {"court appointed": None}}, "assumptions": []}],
        "reply": {"text": "Court appointment is unresolved."},
    })
    plans = [{"id": "appointment"}]
    result = app.prepare_expanded_policy_prompt(question, plans=plans)
    app.answer_reviewed_blueprint.assert_called_once_with(question, plans, caller=None, as_of=None)
    payload = result["payload"]
    assert json.loads(result["prompt"].split("\n\n", 1)[1]) == payload
    assert payload["original_request"] == question
    assert payload["grammar_blueprint"]["reference_bindings"][0]["antecedent"] == "transfer the role"
    assert [row["chunk_id"] for row in payload["retrieved_passages"]] == ["policy-1", "policy-2"]
    assert payload["reviewed_claims"][0]["unknown_facts"] == ["court appointed"]
    assert payload["reviewed_claims"][0]["decision"] is None


def test_expanded_prompt_does_not_expose_passages_on_blocked_request():
    payload = assemble_expanded_policy_prompt("Blocked request", {
        "answer_status": "blocked", "guard_decision": "block",
        "passages": [{"document_id": "private", "chunk_text": "Private text"}],
    })["payload"]
    assert payload["retrieved_passages"] == []
    assert payload["grammar_blueprint"] is None


def test_offline_cognition_plans_without_changing_the_policy_result():
    prepared = assemble_expanded_policy_prompt("Can I appeal?", {
        "answer_status": "insufficient_evidence", "guard_decision": "allow",
        "passages": [{"document_id": "policy-1", "chunk_text": "An appeal requires a written request."}],
    })
    report = asyncio.run(deliberate_expanded_policy(prepared))
    assert report["status"] == "unverified_planning"
    assert report["prepared"]["payload"]["status"] == "insufficient_evidence"
    assert report["artifact"]["inquiry_text"] == prepared["prompt"]
    assert not report["artifact"]["strongly_supported_claims"]


def test_cognition_does_not_run_without_authorized_passages():
    prepared = assemble_expanded_policy_prompt("A blocked question", {"answer_status": "blocked"})
    report = asyncio.run(deliberate_expanded_policy(prepared))
    assert report["status"] == "skipped"
    assert report["artifact"] is None


def test_expanded_fallback_keeps_the_decision_unverified_and_checks_citation_scope():
    prepared = assemble_expanded_policy_prompt("Can I appeal?", {
        "answer_status": "insufficient_evidence", "guard_decision": "allow",
        "passages": [{"document_id": "policy-1", "chunk_text": "An appeal requires a written request."}],
    })
    callback = Mock(return_value='{"decision":"conditional","answer":"Apply in writing.",'
                                 '"citations":["policy-1"],"missing":[]}')
    report = asyncio.run(suggest_expanded_policy_answer(prepared, callback))
    assert report["status"] == "unverified_proposal"
    assert prepared["payload"]["status"] == "insufficient_evidence"
    assert callback.call_args.args[1] == prepared["prompt"]
    callback.return_value = callback.return_value.replace("policy-1", "outside-scope")
    assert asyncio.run(suggest_expanded_policy_answer(prepared, callback))["status"] == "invalid_proposal"
    prepared["payload"]["status"] = "answered"
    callback.reset_mock()
    assert asyncio.run(suggest_expanded_policy_answer(prepared, callback))["status"] == "skipped"
    callback.assert_not_called()


def test_partial_fallback_targets_evidence_gaps_and_skips_missing_user_facts():
    callback = Mock(return_value='{"decision":"insufficient","answer":"The refund rule is missing.",'
                                 '"citations":[],"missing":["refund rule"]}')
    prepared = assemble_expanded_policy_prompt("Can I recover VAT?", {
        "answer_status": "partial", "guard_decision": "allow",
        "passages": [{"document_id": "policy-1", "chunk_text": "Certain purchases qualify for relief."}],
        "policy_gaps": [{"claim_id": "refund", "kind": "rule_or_evidence", "query": "post-purchase refund"}],
    })
    result = asyncio.run(suggest_expanded_policy_answer(prepared, callback))
    assert result["status"] == "unverified_proposal"
    assert "Preserve the verified reviewed claims" in callback.call_args.args[1]
    assert '"claim_id": "refund"' in callback.call_args.args[1]
    assert prepared["payload"]["status"] == "partial"
    prepared["payload"]["policy_gaps"] = [{"claim_id": "refund", "kind": "case_fact"}]
    callback.reset_mock()
    assert asyncio.run(suggest_expanded_policy_answer(prepared, callback)) == {
        "status": "skipped", "reason": "needs_case_facts",
    }
    callback.assert_not_called()

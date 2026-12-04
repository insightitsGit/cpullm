from unittest.mock import Mock

from cpu_llm.evidence_recovery import validate_recovery
from cpu_llm.grammar_logic import build_blueprint
from cpu_llm.query_dictionary import interpret_prompt
from cpu_llm.recursive_retrieval import run_recursive_retrieval


def test_recursive_retry_uses_returned_evidence_and_answers_original(monkeypatch):
    monkeypatch.setattr("cpu_llm.recursive_retrieval._connection_phrases",
                        lambda *args: ("refund", "purchase"))
    app = Mock()
    app.guard.check.return_value.decision = "allow"
    app.query_rewriter.return_value = '{"query":"refund after purchase"}'
    initial = {"answer_status": "insufficient_evidence", "guard_decision": "allow"}
    retrieved = {**initial, "passages": [{"document_id": "one", "chunk_text": "Refund eligibility"}]}
    answer = {"answer_status": "answered", "audit_passed": True,
              "answer_evidence": [{"document_id": "two"}]}
    dispatch = Mock(side_effect=[retrieved, answer])
    question = "Can I get my money back?"
    result = run_recursive_retrieval(app, dispatch, question, {"as_of": 17}, initial,
                                     validate_recovery({"recursive": True, "model": True, "trace": True}))
    assert result["recursive_retrieval"]["stop_reason"] == "verified_answer"
    assert [call.args[3]["_retrieval_hint"] for call in dispatch.call_args_list] == [
        ("refund", "purchase"), "refund after purchase",
    ]
    assert all(call.args[1] == question and call.args[3]["as_of"] == 17 for call in dispatch.call_args_list)
    assert dispatch.call_args_list[0].args[3]["_retained_hits"] is dispatch.call_args_list[1].args[3]["_retained_hits"]
    assert "Refund eligibility" in app.query_rewriter.call_args.args[1]


def test_grammar_blueprint_preserves_distinct_claimant_and_payer():
    request = "Can my mother claim back the VAT paid on the mobility vehicle? I paid on her behalf."
    blueprint = build_blueprint(request, interpret_prompt(request)["phrase_masks"])
    assert blueprint["subject"] == "my mother"
    assert blueprint["action"] == "claim back"
    assert blueprint["action_meaning"] == "seek a refund or recovery"
    assert blueprint["object"] == "the VAT paid on the mobility vehicle"
    assert blueprint["stated_events"] == [{"actor": "I", "action": "paid", "text": "I paid on her behalf"}]

    for subject in ("I", "you", "they"):
        question = f"Can {subject} claim back the VAT?"
        assert build_blueprint(question, interpret_prompt(question)["phrase_masks"])["subject"] == subject


def test_grammar_blueprint_handles_auxiliaries_and_questions_after_context():
    cases = [
        ("Will I pay tax if I move?", "I", "pay", "tax if I move"),
        ("Do I need to update the register?", "I", "need", "to update the register"),
        ("They ended my contract early. Can I use the email as evidence?", "I", "use", "the email as evidence"),
        ("I am planning to transfer the role. Is this allowed?", "I", "transfer", "the role"),
    ]
    for question, subject, action, obj in cases:
        blueprint = build_blueprint(question, interpret_prompt(question)["phrase_masks"])
        assert (blueprint["subject"], blueprint["action"], blueprint["object"]) == (subject, action, obj)


def test_blueprint_keeps_verified_offsets_for_optional_reference_candidates():
    request = "Can I reclaim the VAT? I bought a mobility vehicle. I paid for it."
    backend = Mock()
    left = request.index("a mobility vehicle")
    backend.analyze.return_value = ([{
        "start": 11, "end": 13, "source_start": left, "source_end": left + len("a mobility vehicle"),
        "antecedent": "a mobility vehicle", "backend": "test",
    }], [])
    blueprint = build_blueprint(request, [], reference_backend=backend)
    binding = blueprint["reference_bindings"][0]
    assert binding["mention"] == "it"
    assert request[binding["start"]:binding["end"]] == "it"
    assert binding["antecedent"] == "a mobility vehicle"
    assert blueprint["object"] == "the VAT"


def test_blueprint_resolves_explicit_action_reference_without_entity_guess():
    request = "I am planning to transfer the role. Is this allowed?"
    blueprint = build_blueprint(request, [])
    binding = blueprint["reference_bindings"][0]
    assert binding["kind"] == "proposed_action"
    assert binding["antecedent"] == "transfer the role"
    assert request[binding["start"]:binding["end"]] == "this"


def test_recursive_searches_next_claim_even_if_first_returns_no_new_evidence():
    app = Mock()
    app.guard.check.return_value.decision = "allow"
    app.references = None
    unchanged = {"answer_status": "insufficient_evidence", "guard_decision": "allow",
                 "passages": [{"document_id": "one", "chunk_text": "Existing rule."}]}
    dispatch = Mock(return_value=unchanged)
    gaps = [{"claim_id": "refund", "kind": "rule_or_evidence", "query": "post-purchase refund"},
            {"claim_id": "eligibility", "kind": "rule_or_evidence", "query": "vehicle eligibility"},
            {"claim_id": "timing", "kind": "case_fact", "unknown_facts": ["purchase date"]}]
    result = run_recursive_retrieval(app, dispatch, "Can I claim back VAT?", {"as_of": 17}, unchanged,
        validate_recovery({"trace": True}), expanded={"payload": {
            "retrieved_passages": [{"chunk_id": "one", "excerpt": "Existing rule."}]}}, claim_gaps=gaps)
    assert [call.args[3]["_retrieval_hint"] for call in dispatch.call_args_list] == [
        "post-purchase refund", "vehicle eligibility",
    ]
    assert [row["target_claim"] for row in result["recursive_retrieval"]["rounds"]] == ["refund", "eligibility"]
    assert result["recursive_retrieval"]["stop_reason"] == "claim_queries_exhausted"

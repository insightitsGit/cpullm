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

from cpu_llm.policy_clarification import policy_clarification


def test_clarification_asks_only_for_fact_with_opposing_decisions():
    gaps = [
        {"kind": "case_fact", "claim_id": "background", "unknown_facts": ["age"], "branch_witnesses": {}},
        {"kind": "case_fact", "claim_id": "appeal", "unknown_facts": ["notice received"],
         "branch_witnesses": {"notice received": [{"decision": "deny"}, {"decision": "allow"}]}},
    ]
    result = policy_clarification(gaps, [{"id": "appeal", "fact_questions": {
        "notice received": "Did you receive the notice?",
    }}])
    assert result["status"] == "ask_case_fact"
    assert result["question"] == "Did you receive the notice?"


def test_missing_rule_does_not_turn_into_a_personal_question():
    result = policy_clarification([{"kind": "rule_or_evidence", "claim_id": "refund"}])
    assert result == {"status": "needs_policy_evidence", "claim_ids": ["refund"]}

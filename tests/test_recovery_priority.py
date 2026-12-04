from cpu_llm.recovery_priority import prioritize_recovery, validate_action_statistics


def test_measured_utility_reorders_only_measured_actions_of_same_kind():
    gaps = [{"claim_id": key, "kind": kind} for key, kind in [
        ("slow", "rule_or_evidence"), ("unmeasured", "rule_or_evidence"),
        ("ask", "case_fact"), ("fast", "rule_or_evidence"),
    ]]
    stats = validate_action_statistics({
        "slow": {"successes": 1, "trials": 10, "benefit": 10, "cost": 1},
        "fast": {"successes": 8, "trials": 10, "benefit": 10, "cost": 2},
        "ask": {"successes": 0, "trials": 0, "benefit": 10, "cost": 1},
    })
    result = prioritize_recovery(gaps, stats)
    assert [gap["claim_id"] for gap in result] == ["fast", "unmeasured", "ask", "slow"]
    assert "action_priority" not in result[2]
    assert [gap["claim_id"] for gap in prioritize_recovery(gaps, {})] == [
        "slow", "unmeasured", "ask", "fast",
    ]

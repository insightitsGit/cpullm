"""Optional action ranking from measured outcomes and declared utility."""
import math


def validate_action_statistics(statistics):
    if statistics is None:
        return {}
    if not isinstance(statistics, dict) or len(statistics) > 32:
        raise ValueError("action_statistics must map at most 32 claim IDs to measurements")
    for key, row in statistics.items():
        if (not isinstance(key, str) or not isinstance(row, dict)
                or set(row) != {"successes", "trials", "benefit", "cost"}
                or any(type(row[field]) is not int for field in ("successes", "trials"))
                or not 0 <= row["successes"] <= row["trials"] <= 1_000_000
                or any(type(row[field]) not in (int, float) or not 0 <= row[field] <= 1_000_000
                       or not math.isfinite(row[field]) for field in ("benefit", "cost"))):
            raise ValueError("invalid action statistics")
    return statistics


def prioritize_recovery(gaps, statistics):
    result = []
    for gap in gaps:
        row = statistics.get(gap["claim_id"])
        if row and row["trials"]:
            # Uniform Beta(1, 1) prior over whether this action resolves a gap.
            probability = (row["successes"] + 1) / (row["trials"] + 2)
            gap = {**gap, "action_priority": {"posterior_mean": probability,
                                             "expected_utility": probability * row["benefit"] - row["cost"]}}
        result.append(gap)
    # Rank measured actions within their own category. Unmeasured actions keep
    # their original positions and remain eligible.
    for kind in ("case_fact", "rule_or_evidence"):
        positions = [i for i, gap in enumerate(result) if gap["kind"] == kind and "action_priority" in gap]
        ranked = sorted((result[i] for i in positions),
                        key=lambda gap: gap["action_priority"]["expected_utility"], reverse=True)
        for i, gap in zip(positions, ranked):
            result[i] = gap
    return result

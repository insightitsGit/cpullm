"""Route unresolved reviewed claims to a fact question or evidence search."""
from cpu_llm.policy_node import PolicyFormatError, _atom


def decisive_fact_witnesses(policy, fact):
    """Return two evaluator branches that differ only in the requested fact."""
    by_world = {}
    for branch in policy.get("branches", []):
        values = branch["assignment"]
        if fact in values:
            shared = tuple(sorted((key, value) for key, value in values.items() if key != fact))
            by_world.setdefault(shared, {})[values[fact]] = branch
    for pair in by_world.values():
        if False not in pair or True not in pair:
            continue
        decisions = {pair[False]["decision"], pair[True]["decision"]}
        if len(decisions) == 2 and decisions <= {"allow", "deny", "insufficient"}:
            return [{"assignment": pair[value]["assignment"], "decision": pair[value]["decision"],
                     "governing_rules": pair[value]["governing_rules"]} for value in (False, True)]
    return []


def resolve_policy_gaps(plans, evaluated):
    by_id = {plan["id"]: plan for plan in plans}
    gaps = []
    for claim in evaluated.get("reviewed_claims", []):
        plan = by_id[claim["id"]]
        policy = claim.get("policy") or {}
        facts = policy.get("decisive_unknowns", [])
        if claim["status"] == "needs_clarification" and facts:
            gaps.append({"claim_id": claim["id"], "kind": "case_fact", "unknown_facts": facts,
                         "questions": [f"Can you confirm whether this is true: {fact}?" for fact in facts],
                         "branch_witnesses": {fact: decisive_fact_witnesses(policy, fact) for fact in facts}})
        elif claim["status"] == "insufficient_evidence":
            gaps.append({"claim_id": claim["id"], "kind": "rule_or_evidence",
                         "query": plan.get("search_hint") or plan["topic"],
                         "reason": claim["text"]})
    return gaps


def validate_gap_answers(gaps, answers):
    permitted = {gap["claim_id"]: set(gap["unknown_facts"])
                 for gap in gaps if gap["kind"] == "case_fact"}
    if not isinstance(answers, dict) or not answers:
        raise ValueError("supply Boolean answers by claim ID and requested fact name")
    confirmed = {}
    for claim_id, facts in answers.items():
        if claim_id not in permitted or not isinstance(facts, dict) or not facts:
            raise ValueError("only claims awaiting case facts can be resumed")
        checked = {}
        for name, value in facts.items():
            if not isinstance(name, str) or type(value) is not bool:
                raise ValueError("each requested fact requires a Boolean answer")
            try:
                fact = _atom(name)
            except PolicyFormatError as exc:
                raise ValueError("invalid requested fact name") from exc
            if fact not in permitted[claim_id] or fact in checked:
                raise ValueError("each answer must name a distinct requested fact")
            checked[fact] = value
        confirmed[claim_id] = checked
    return confirmed

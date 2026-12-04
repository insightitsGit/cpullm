"""Choose the next question from unresolved, decision-changing policy facts."""


def policy_clarification(gaps, plans=()):
    by_id = {plan["id"]: plan for plan in plans}
    for gap in gaps:
        if gap["kind"] != "case_fact":
            continue
        custom = by_id.get(gap["claim_id"], {}).get("fact_questions", {})
        for fact in gap["unknown_facts"]:
            witnesses = (gap.get("branch_witnesses") or {}).get(fact, [])
            if len(witnesses) != 2 or {branch["decision"] for branch in witnesses} != {"allow", "deny"}:
                continue
            question = custom.get(fact) if isinstance(custom, dict) else None
            if (not isinstance(question, str) or not 1 <= len(question) <= 240
                    or not question.isprintable() or not question.endswith("?")):
                question = f"Can you confirm whether this is true: {fact}?"
            return {"status": "ask_case_fact", "claim_id": gap["claim_id"], "fact": fact,
                    "question": question, "branch_witnesses": witnesses}
    open_rules = [gap["claim_id"] for gap in gaps if gap["kind"] == "rule_or_evidence"]
    if open_rules:
        return {"status": "needs_policy_evidence", "claim_ids": open_rules}
    return {"status": "no_targeted_question"}

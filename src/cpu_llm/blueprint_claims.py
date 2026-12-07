"""Route grammar blueprints to explicitly reviewed claim plans."""
from cpu_llm.claim_applicability import match_claim, validate_claim_plan
from cpu_llm.grammar_logic import build_blueprint
from cpu_llm.policy_clarification import policy_clarification
from cpu_llm.policy_gap_resolver import resolve_policy_gaps, validate_gap_answers
from cpu_llm.query_dictionary import interpret_prompt


def _belongs_to_plan(task, match):
    policy = task.get("policy") or {}
    approval, allowed_rules = match
    governing = {key for branch in policy.get("branches", []) for key in branch["governing_rules"]}
    return ((policy.get("publication") or {}).get("approval_sha256") == approval
            and bool(governing) and governing <= allowed_rules)


def resolve_blueprint_claims(app, question, plans, *, caller=None, as_of=None, baseline=None,
                             expanded=None, gap_answers=None):
    if not isinstance(plans, (list, tuple)) or len(plans) > 32:
        raise ValueError("reviewed claim plans must be a list of at most 32 entries")
    if baseline is None:
        baseline = app.ask(question, caller=caller, as_of=as_of, recovery={"recursive": True, "trace": True})
    if (baseline.get("answer_status") != "insufficient_evidence"
            or baseline.get("guard_decision") != "allow"):
        return baseline
    payload = expanded["payload"] if expanded is not None else None
    blueprint = (payload or {}).get("grammar_blueprint")
    if blueprint is None:
        blueprint = (baseline.get("recursive_retrieval") or {}).get("grammar_logic", {}).get("blueprint")
    if blueprint is None:
        intent = interpret_prompt(question)
        annotations = (baseline.get("prompt_ingestion") or {}).get("annotations", {}).get("spans", [])
        backend = getattr(getattr(app, "references", None), "backend", None)
        blueprint = build_blueprint(question, intent["phrase_masks"], annotations,
                                    reference_backend=backend)
    if blueprint is None:
        return baseline

    claims, assumptions, matched, decisions, confirmed = {}, {}, {}, [], {}
    for plan in plans:
        constraints = validate_claim_plan(plan)
        key = plan["id"]
        decision = match_claim(question, blueprint, constraints)
        decisions.append({"id": key, "match_decision": decision})
        if decision != "matched":
            continue
        if key in claims:
            raise ValueError("reviewed claim IDs must be unique")
        facts = plan.get("assumptions", ())
        if (not isinstance(facts, (list, tuple))
                or any(not isinstance(fact, str) or not fact.isprintable() for fact in facts)):
            raise ValueError("claim assumptions must be a list of single-line policy facts")
        claims[key] = (f"Approved policy: {plan['topic']}\nSource: {plan['source']}\n"
                       f"Effective on: {plan['effective_on']}\nScenario:\n" + "\n".join(facts))
        assumptions[key] = list(facts)
        matched[key] = (plan["approval_sha256"], constraints["rule_ids"])
    if not claims:
        return {**baseline, "claim_matches": decisions}

    reviewed = app.evaluate_policy_claims(claims, caller=caller, as_of=as_of)
    if gap_answers is not None:
        confirmed = validate_gap_answers(resolve_policy_gaps(plans, {
            "reviewed_claims": [task for task in reviewed["task_results"]
                                if _belongs_to_plan(task, matched[task["id"]])],
        }), gap_answers)
        for key, facts in confirmed.items():
            field_lines = [f"{fact} = {str(value).lower()}" for fact, value in facts.items()]
            claims[key] += "\n" + "\n".join(field_lines)
        reviewed = app.evaluate_policy_claims(claims, caller=caller, as_of=as_of)
    retrieved = {row["chunk_id"]: row["excerpt"] for row in payload["retrieved_passages"]} if payload is not None else None
    tasks = reviewed["task_results"]
    lines = []
    unresolved = []
    for task in tasks:
        task["assumptions"] = assumptions[task["id"]]
        if task["id"] in confirmed:
            task["confirmed_facts"] = confirmed[task["id"]]
        if task["answer_evidence"] or task["status"] == "needs_clarification":
            if not _belongs_to_plan(task, matched[task["id"]]):
                task.pop("policy")
                task.pop("grounding", None)
                task.update(status="insufficient_evidence", text="The governing rule is outside the reviewed claim plan.",
                            answer_evidence=[])
            elif retrieved is not None and any(
                    proof["quote"] not in retrieved.get(proof["document_id"], "") for proof in task["answer_evidence"]):
                task.pop("policy")
                task.pop("grounding", None)
                task.update(status="insufficient_evidence", text="The expanded request did not retrieve the governing evidence.",
                            answer_evidence=[])
        if task["status"] == "derived_inference" and task["answer_evidence"]:
            scope = ", ".join(task["assumptions"])
            quotes = " ".join(f'“{proof["quote"]}”' for proof in task["answer_evidence"])
            line = f"{task['id']}: {task['text']} {quotes}"
            if scope:
                line = f"If {scope}: {line}"
            lines.append(line)
        else:
            unresolved.append(f"{task['id']}: {task['text']}")
    gaps = resolve_policy_gaps(plans, {"reviewed_claims": tasks})
    next_step = policy_clarification(gaps, plans)
    questions = [next_step["question"]] if next_step["status"] == "ask_case_fact" else []
    if not lines:
        result = {**baseline, "reviewed_claims": tasks, "claim_matches": decisions, "policy_gaps": gaps,
                  "policy_clarification": next_step}
        if questions:
            text = "\n".join([baseline["reply"]["text"], *questions])
            result["reply"] = {**baseline["reply"], "text": text, "body": text}
        return result
    reviewed_complete = not unresolved and len(tasks) == len(plans)
    remainder = [] if confirmed and reviewed_complete else [baseline["reply"]["text"]]
    text = "\n".join([*lines, *unresolved, *remainder, *questions])
    evidence = [proof for task in tasks if task["status"] == "derived_inference" for proof in task["answer_evidence"]]
    return {**baseline, "answer_status": "partial", "status": "partial",
            "reviewed_claims": tasks, "reviewed_claims_complete": reviewed_complete,
            "claim_matches": decisions, "policy_gaps": gaps,
            "policy_clarification": next_step, "answer_evidence": evidence,
            "reply": {"text": text, "body": text, "answer_status": "partial",
                      "answer_evidence": evidence}}

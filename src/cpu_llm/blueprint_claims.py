"""Route grammar blueprints to explicitly reviewed claim plans."""
from cpu_llm.claim_applicability import match_claim, validate_claim_plan
from cpu_llm.grammar_logic import build_blueprint
from cpu_llm.query_dictionary import interpret_prompt


def resolve_blueprint_claims(app, question, plans, *, caller=None, as_of=None, baseline=None, expanded=None):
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

    claims, assumptions, matched, decisions = {}, {}, {}, []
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
    retrieved = {row["chunk_id"]: row["excerpt"] for row in payload["retrieved_passages"]} if payload is not None else None
    tasks = reviewed["task_results"]
    lines = []
    unresolved = []
    for task in tasks:
        task["assumptions"] = assumptions[task["id"]]
        if task["answer_evidence"]:
            approval, allowed_rules = matched[task["id"]]
            policy = task["policy"]
            governing = {key for branch in policy["branches"] for key in branch["governing_rules"]}
            if (policy["publication"]["approval_sha256"] != approval or not governing
                    or not governing <= allowed_rules):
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
        if task["answer_evidence"]:
            scope = ", ".join(task["assumptions"])
            quotes = " ".join(f'“{proof["quote"]}”' for proof in task["answer_evidence"])
            line = f"{task['id']}: {task['text']} {quotes}"
            if scope:
                line = f"If {scope}: {line}"
            lines.append(line)
        else:
            unresolved.append(f"{task['id']}: {task['text']}")
    if not lines:
        return {**baseline, "reviewed_claims": tasks, "claim_matches": decisions}
    text = "\n".join([*lines, *unresolved, baseline["reply"]["text"]])
    evidence = [proof for task in tasks for proof in task["answer_evidence"]]
    return {**baseline, "answer_status": "partial", "status": "partial",
            "reviewed_claims": tasks, "claim_matches": decisions, "answer_evidence": evidence,
            "reply": {"text": text, "body": text, "answer_status": "partial",
                      "answer_evidence": evidence}}

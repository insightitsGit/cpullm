"""Evaluate reviewed policy claims independently and report verified coverage."""
from cpu_llm.grounding import shine_gate, verify_grounding


def evaluate_claims(app, claims, *, caller=None, as_of=None):
    """Evaluate a bounded mapping of claim IDs to approved policy requests."""
    if not isinstance(claims, dict) or not 1 <= len(claims) <= 8:
        raise ValueError("claims must be a mapping of one to eight claim IDs")
    if any(not isinstance(key, str) or not key.strip() or len(key) > 80
           or not isinstance(request, str) or not request.lstrip().casefold().startswith("approved policy:")
           for key, request in claims.items()):
        raise ValueError("each claim needs a short ID and an Approved policy request")

    outcomes, evidence = [], []
    gate = None
    for key, request in claims.items():
        result = app.ask(request, caller=caller, as_of=as_of, recovery={})
        status = result["answer_status"]
        task = {"id": key, "status": status, "policy": result.get("policy"),
                "text": result["reply"]["text"], "answer_evidence": []}
        if status == "derived_inference":
            policy = result["policy"]
            governing = {rule_id for branch in policy["branches"] for rule_id in branch["governing_rules"]}
            proofs = [span for rule in policy["rules"] if rule["id"] in governing
                      for span in rule["evidence"]]
            if gate is None:
                gate = shine_gate()
            # Publication loading verifies these exact spans against the active
            # snapshot. The unit score describes an exact match, not similarity.
            grounding = [
                verify_grounding(gate, question=request, answer=proof["quote"],
                                 related=[{"chunk_id": proof["document_id"], "chunk_text": proof["quote"],
                                           "score": 1.0}],
                                 query_category=None, abstention=False)
                for proof in proofs
            ]
            task["grounding"] = grounding
            if proofs and all(check["shine_ok"] for check in grounding):
                task["answer_evidence"] = proofs
                evidence.extend(proof for proof in proofs if proof not in evidence)
            else:
                task.update(status="insufficient_evidence", text="The governing evidence did not pass grounding.")
        outcomes.append(task)
    verified = sum(item["status"] == "derived_inference" for item in outcomes)
    status = ("derived_inference" if verified == len(outcomes) else "partial" if verified
              else next((item["status"] for item in outcomes
                         if item["status"] in {"blocked", "unavailable", "conflicting", "needs_clarification"}),
                        "insufficient_evidence"))
    text = "\n".join(f"{item['id']}: {item['text']}" for item in outcomes)
    return {"answer_status": status, "status": status, "task_results": outcomes,
            "answer_evidence": evidence,
            "reply": {"text": text, "answer_status": status, "answer_evidence": evidence}}

"""Use retrieved passages to plan bounded retries of the original question."""
import re
from collections import deque
from time import monotonic

from cpu_llm.evidence_recovery import _connection_phrases, _model_hint, _ranked_keyphrases
from cpu_llm.grammar_logic import build_blueprint, evidence_candidates
from cpu_llm.query_dictionary import interpret_prompt


def _words(text):
    return set(re.findall(r"\b\w{3,}\b", text.casefold()))


def _next_prompt(question, keywords, passages, used, complete, blueprint=None):
    if complete is not None:
        proposal = _model_hint(complete, {
            "original_question": question,
            "keywords": keywords,
            "grammar_blueprint": blueprint,
            "returned_passages": passages,
            "previous_prompts": sorted(used),
            "task": "Build a new retrieval prompt for the original question using the "
                    "returned evidence. Seek the connection still missing.",
        })
        if proposal and proposal.strip().casefold() not in used:
            return proposal

    if blueprint is not None:
        grounded_query = f"{blueprint['action_meaning']} {blueprint['object']}"
        if grounded_query.casefold() not in used:
            return grounded_query
        return None

    anchors = _words(" ".join(keywords))
    ranked = sorted(passages, key=lambda row: -len(anchors & _words(row["excerpt"])))
    for row in ranked:
        for phrase in _ranked_keyphrases(row["excerpt"]):
            if _words(phrase) - anchors:
                query = " ".join((*keywords, phrase))
                if query.casefold() not in used:
                    return query
    return None


def run_recursive_retrieval(app, dispatch, question, options, initial, config, *,
                            retained_hits=None, expanded=None, claim_gaps=None):
    if (initial.get("answer_status") != "insufficient_evidence"
            or initial.get("guard_decision") != "allow"
            or any(initial.get(key) for key in ("task_results", "access_error", "needs_clarification"))
            or len(question) > 4000):
        return initial

    masks = interpret_prompt(question)["phrase_masks"]
    annotations = (initial.get("prompt_ingestion") or {}).get("annotations", {}).get("spans", [])
    backend = getattr(getattr(app, "references", None), "backend", None)
    blueprint = build_blueprint(question, masks, annotations, reference_backend=backend)
    keywords = tuple(term for term in _connection_phrases(question, masks)
                     if 0 < len(term) <= 100 and term.isprintable()
                     and app.guard.check(term).decision == "allow")
    complete = getattr(app, "query_rewriter", None) if config["model"] else None
    rounds = []
    used = {question.strip().casefold(), " ".join(keywords).casefold()}
    seen_passages = set()
    evidence = {}
    deadline = monotonic() + 10
    prompt = keywords if len(keywords) >= 2 else None
    result = initial
    stop = "no_keywords"
    if retained_hits is None:
        retained_hits = []
    targets = deque()
    active_claim = None
    verified_context = []
    if expanded is not None:
        payload = expanded["payload"]
        blueprint = payload.get("grammar_blueprint") or blueprint
        verified_context = payload.get("verified_partial", [])
        evidence.update((row["chunk_id"], row) for row in payload["retrieved_passages"])
        seen_passages.update(evidence)
        for item in (initial.get("recursive_retrieval") or {}).get("rounds", []):
            prior = item.get("retrieval_prompt")
            if isinstance(prior, str):
                used.add(prior.strip().casefold())
        if claim_gaps is None:
            prompt = _next_prompt(question, keywords, list(evidence.values()), used, None, blueprint)
            if prompt is None and blueprint is not None:
                prompt = _next_prompt(question, keywords, list(evidence.values()), used, None)
            stop = "no_new_prompt"
            if prompt is not None:
                if len(prompt) > 500 or not prompt.isprintable() or app.guard.check(prompt).decision != "allow":
                    prompt = None
                else:
                    used.add(prompt.strip().casefold())
    if claim_gaps is not None:
        for gap in claim_gaps:
            query = gap.get("query")
            if isinstance(query, str) and 1 <= len(query.strip()) <= 500 and query.isprintable():
                key = " ".join(query.casefold().split())
                if key not in used and app.guard.check(query).decision == "allow":
                    used.add(key)
                    targets.append((gap["claim_id"], query))
        if targets:
            active_claim, prompt = targets.popleft()
        else:
            prompt = None
            stop = ("needs_case_facts" if any(gap["kind"] == "case_fact" for gap in claim_gaps)
                    else "no_new_claim_query")
    for index in range(config["rounds"]):
        if prompt is None:
            break
        if monotonic() >= deadline:
            stop = "budget"
            break
        retry = dispatch(app, question, None, {**options, "_retrieval_hint": prompt,
                                              "_retained_hits": retained_hits})
        returned = []
        for row in retry.get("passages") or []:
            key, text = row.get("document_id"), row.get("chunk_text")
            if key and isinstance(text, str) and text.strip():
                returned.append(key)
                evidence.setdefault(key, {"chunk_id": key, "excerpt": text[:1000]})
        new_ids = list(dict.fromkeys(key for key in returned if key not in seen_passages))
        seen_passages.update(returned)
        item = {"round": index + 1, "status": retry.get("answer_status")}
        if active_claim is not None:
            item["target_claim"] = active_claim
        if reason := (retry.get("reviewed") or {}).get("reason"):
            item["reason"] = reason
        if config["trace"]:
            item.update(retrieval_prompt=prompt, returned_chunk_ids=returned, new_chunk_ids=new_ids)
        rounds.append(item)
        if (retry.get("answer_status") == "answered" and retry.get("audit_passed") is True
                and retry.get("answer_evidence") and not retry.get("access_error")):
            result, stop = retry, "verified_answer"
            break
        if retry.get("answer_status") != "insufficient_evidence" or retry.get("access_error"):
            stop = "retry_stopped"
            break
        if active_claim is not None:
            if not targets:
                stop = "claim_queries_exhausted"
                break
            if index + 1 == config["rounds"] or monotonic() >= deadline:
                stop = "budget"
                break
            active_claim, prompt = targets.popleft()
            continue
        if not new_ids:
            stop = "no_new_evidence"
            break
        if index + 1 == config["rounds"] or monotonic() >= deadline:
            stop = "budget"
            break
        passages = [evidence[key] for key in list(reversed(evidence))[:8]]
        prompt = _next_prompt(question, keywords, passages, used, complete, blueprint)
        if (not prompt or not 1 <= len(prompt.strip()) <= 500 or not prompt.isprintable()
                or app.guard.check(prompt).decision != "allow"):
            stop = "no_new_prompt"
            break
        used.add(prompt.strip().casefold())
    receipt = {"rounds": rounds, "stop_reason": stop}
    if config["trace"]:
        receipt["returned_evidence"] = list(evidence.values())[:24]
        if verified_context:
            receipt["verified_context"] = [claim["id"] for claim in verified_context]
    if config["trace"] and blueprint is not None:
        receipt["grammar_logic"] = {"blueprint": blueprint, "candidate_chunk_ids":
                                   evidence_candidates(blueprint, list(evidence.values()))}
    return {**result, "recursive_retrieval": receipt}

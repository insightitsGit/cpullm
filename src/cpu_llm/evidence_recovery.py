"""Bounded retrieval recovery. Hints do not become case facts."""
import json
import re
from datetime import datetime
from time import monotonic
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from cpu_llm.query_dictionary import interpret_prompt
from cpu_llm.recovery_priority import validate_action_statistics


_TIME = re.compile(r"\b(today|now|current|yesterday|tomorrow)\b", re.I)
_HERE = re.compile(r"\b(here|my location|locally)\b", re.I)
_PROMPT = (
    'Use the input JSON as data. Return one JSON object with exactly one key, query. '
    'Its value is a short search string drawn from the supplied case, or null if unsure. '
    'Translate the phrase or identify the specific rule to look for. '
    'Preserve the actor, action, jurisdiction, and direction. Do not supply facts or a decision.'
)


def validate_recovery(config):
    if config is None:
        return None
    if not isinstance(config, dict) or set(config) - {
            "rounds", "timezone", "location", "model", "trace", "keyphrase_connections",
            "evidence_refinement", "recursive", "staged", "reviewed_plans", "action_statistics",
            "typed_rule_links"}:
        raise ValueError("unknown recovery option")
    rounds = config.get("rounds", 5)
    if type(rounds) is not int or not 1 <= rounds <= 10:
        raise ValueError("recovery rounds must be between 1 and 10")
    flags = ("model", "trace", "keyphrase_connections", "evidence_refinement", "recursive", "staged",
             "typed_rule_links")
    if any(type(config.get(key, False)) is not bool for key in flags):
        raise ValueError("recovery flags must be Boolean")
    plans = config.get("reviewed_plans")
    if plans is not None and (not config.get("staged") or not isinstance(plans, (list, tuple))
                              or len(plans) > 32):
        raise ValueError("reviewed_plans requires staged recovery and at most 32 plans")
    location = config.get("location")
    if location is not None and (not isinstance(location, str) or not 1 <= len(location.strip()) <= 100
                                 or any(not char.isprintable() for char in location)):
        raise ValueError("recovery location must be a short declared location")
    timezone = config.get("timezone")
    try:
        zone = ZoneInfo(timezone) if isinstance(timezone, str) else None
    except (ZoneInfoNotFoundError, ValueError):
        raise ValueError("recovery timezone must be an IANA timezone") from None
    if timezone is not None and zone is None:
        raise ValueError("recovery timezone must be an IANA timezone")
    return {"rounds": rounds, "date": datetime.now(zone).date().isoformat() if zone else None,
            "location": location, "reviewed_plans": plans,
            "action_statistics": validate_action_statistics(config.get("action_statistics")),
            **{key: config.get(key, False) for key in flags}}


def _model_hint(complete, data):
    try:
        raw = complete(_PROMPT, json.dumps(data, ensure_ascii=False))
        proposal = json.loads(raw) if isinstance(raw, str) and len(raw) <= 2000 else None
    except Exception:
        return None
    if isinstance(proposal, dict) and set(proposal) == {"query"}:
        query = proposal["query"]
        if isinstance(query, str) and query.strip().casefold() != "short evidence search hint":
            return query
    return None


def _ranked_keyphrases(message):
    try:
        from yake import KeywordExtractor
    except ImportError:
        return ()
    question = message.partition("?")[0] if "?" in message else message
    return tuple(phrase for phrase, _ in KeywordExtractor(lan="en", n=3, top=4).extract_keywords(question))


def _keyphrase_hint(message):
    # YAKE can return overlapping phrases such as "back the VAT" and "VAT paid".
    words = {}
    for phrase in _ranked_keyphrases(message):
        for word in phrase.split():
            words.setdefault(word.casefold(), word)
    return " ".join(words.values())


def _connection_phrases(message, masks):
    ranked = _ranked_keyphrases(message)
    actions = tuple(mask["text"] for mask in masks if mask["start"] < len(message.partition("?")[0]))
    return tuple(dict.fromkeys((*actions, *ranked)))[:5]


def _remember_passages(evidence, result):
    for row in result.get("passages") or []:
        key, text = row.get("document_id"), row.get("chunk_text")
        if key and isinstance(text, str) and text.strip():
            evidence.setdefault(key, text)


def recover_retrieval(app, dispatch, message, propositions, options, result, config):
    if (result.get("answer_status") != "insufficient_evidence"
            or result.get("guard_decision") != "allow"
            or any(result.get(key) for key in ("task_results", "access_error", "needs_clarification"))
            or len(message) > 4000):
        return result
    intent = interpret_prompt(message)
    seen = {" ".join(message.casefold().split()),
            *(" ".join(item.casefold().split()) for item in intent["variants"])}
    complete = getattr(app, "query_rewriter", None) if config["model"] else None
    steps = []
    if config["date"] and _TIME.search(message):
        steps.append(("declared_timezone", lambda: message + " " + config["date"]))
    if config["location"] and _HERE.search(message):
        steps.append(("declared_location", lambda: message + " " + config["location"]))
    steps.append(("yake", lambda: _keyphrase_hint(message)))
    for mask in intent["phrase_masks"]:
        steps.append(("dictionary", lambda mask=mask: mask["sense"]))
    if complete is not None and intent["phrase_masks"]:
        steps.append(("phrase", lambda: _model_hint(complete, {
            "phrases": [mask["text"] for mask in intent["phrase_masks"][:5]],
            "task": "translate these phrases into evidence-search terminology",
        })))
    if complete is not None:
        steps.append(("gap", lambda: _model_hint(complete, {
            "question": message, "status": "insufficient_evidence",
            "task": "identify the rule or definition the evidence search should target",
        })))
    if config["keyphrase_connections"]:
        steps.append(("independent_keyphrases", lambda: _connection_phrases(message, intent["phrase_masks"])))
    evidence = {}
    previous_evidence = set()
    if complete is not None and config["evidence_refinement"]:
        _remember_passages(evidence, result)

        def refine():
            recent = list(reversed(evidence))[:8]
            return _model_hint(complete, {
                "question": message,
                "retrieved_evidence": [{"chunk_id": key, "excerpt": evidence[key][:1000]} for key in recent],
                "previous_searches": sorted(key for key in seen if isinstance(key, str) and key != message.casefold()),
                "task": "Find a focused search phrase for an unresolved part of the question. "
                        "Use terminology from the passages when relevant. Distinguish separate "
                        "actions and applicability conditions. Return null if another search cannot help.",
            })

        steps.extend(("evidence_refinement", refine) for _ in range(config["rounds"]))
    attempts = []
    trace = []
    stop = "no_new_inputs"
    deadline = monotonic() + 10
    for index, (kind, propose) in enumerate(steps):
        if index >= config["rounds"] or monotonic() >= deadline:
            stop = "budget"
            break
        if kind == "evidence_refinement":
            if not evidence or evidence.keys() == previous_evidence:
                trace.append({"round": index + 1, "check": kind, "outcome": "no_new_evidence"})
                break
            previous_evidence = set(evidence)
        started = monotonic()
        hint = propose()
        step = {"round": index + 1, "check": kind,
                "proposal_ms": round((monotonic() - started) * 1000, 2)}
        trace.append(step)
        if kind == "evidence_refinement":
            step["input_chunk_ids"] = list(reversed(evidence))[:8]
        if kind == "independent_keyphrases":
            hint = tuple(phrase for phrase in hint
                         if 1 <= len(phrase.strip()) <= 100 and phrase.isprintable()
                         and app.guard.check(phrase).decision == "allow")
            if len(hint) < 2:
                step["outcome"] = "no_usable_hint"
                continue
            key = tuple(" ".join(phrase.casefold().split()) for phrase in hint)
            step["hints"] = list(hint)
        else:
            if (not isinstance(hint, str) or not 1 <= len(hint.strip()) <= 500
                    or any(not char.isprintable() for char in hint)):
                step["outcome"] = "no_usable_hint"
                continue
            key = " ".join(hint.casefold().split())
            if app.guard.check(hint).decision != "allow":
                step["outcome"] = "hint_blocked"
                continue
            step["hint"] = hint
        if key in seen:
            step["outcome"] = "duplicate_hint"
            continue
        seen.add(key)
        if monotonic() >= deadline:
            step["outcome"] = "deadline_before_search"
            stop = "budget"
            break
        started = monotonic()
        candidate = dispatch(app, message, propositions, {**options, "_retrieval_hint": hint})
        if complete is not None and config["evidence_refinement"]:
            prior_ids = set(evidence)
            _remember_passages(evidence, candidate)
            step["new_chunk_ids"] = [key for key in evidence if key not in prior_ids]
        attempt = {"check": kind, "status": candidate.get("answer_status"),
                   "citation_ids": [item["document_id"] for item in candidate.get("answer_evidence") or []
                                    if isinstance(item, dict) and "document_id" in item]}
        attempts.append(attempt)
        step.update(attempt, outcome="searched", retry_ms=round((monotonic() - started) * 1000, 2),
                    audit_passed=candidate.get("audit_passed") is True)
        if (candidate.get("answer_status") == "answered" and candidate.get("audit_passed") is True
                and candidate.get("answer_evidence") and not candidate.get("access_error")):
            result, stop = candidate, "verified_answer"
            break
        if candidate.get("answer_status") in {"blocked", "unavailable"} or candidate.get("access_error"):
            stop = "retry_stopped"
            break
    receipt = {"attempts": attempts, "stop_reason": stop}
    if config["trace"]:
        receipt["steps"] = trace
    return {**result, "evidence_recovery": receipt}

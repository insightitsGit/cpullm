"""Match grammatical claims against reviewed applicability constraints."""
import re


_NEGATION = re.compile(r"\b(?:not|never|cannot|no|without)\b|n['’]t\b", re.I)
_DISJUNCTION = re.compile(r"\b(?:or|either|versus)\b", re.I)
_UNIVERSAL = re.compile(r"\b(?:all|every|each)\b", re.I)
_LOCATION_CUES = {
    "origin": r"\b(?:from|originating in)\s+(?:the\s+)?",
    "destination": r"\b(?:to|into|destined for)\s+(?:the\s+)?",
    "jurisdiction": r"\b(?:in|under the laws of)\s+(?:the\s+)?",
}
_SCOPE_FIELDS = {"actor", "origin", "destination", "jurisdiction", "timing"}


def _phrase(text, phrase):
    return re.search(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", text, re.I) is not None


def _values(value):
    if isinstance(value, str) and value.strip():
        return (value.strip(),)
    if (isinstance(value, (list, tuple)) and 1 <= len(value) <= 12
            and all(isinstance(item, str) and item.strip() for item in value)):
        return tuple(item.strip() for item in value)
    raise ValueError("claim constraints require a phrase or a bounded list of phrases")


def validate_claim_plan(plan):
    if not isinstance(plan, dict):
        raise ValueError("reviewed claim plans must be objects")
    for field in ("id", "topic", "source", "effective_on", "approval_sha256"):
        if not isinstance(plan.get(field), str) or not plan[field].strip() or not plan[field].isprintable():
            raise ValueError(f"reviewed claim plan requires {field}")
    if not re.fullmatch(r"[0-9a-f]{64}", plan["approval_sha256"]):
        raise ValueError("reviewed claim plan requires a valid approval digest")
    required = _values(plan.get("rule_ids"))
    if len(set(required)) != len(required):
        raise ValueError("reviewed claim rule IDs must be unique")
    scope = plan.get("scope")
    if not isinstance(scope, dict) or scope.keys() - _SCOPE_FIELDS:
        raise ValueError("reviewed claim plan requires explicit scope constraints")
    if plan.get("polarity") not in {"positive", "negative"}:
        raise ValueError("reviewed claim plan requires an explicit polarity")
    quantifier = plan.get("quantifier", "limited")
    if quantifier not in ("limited", "universal"):
        raise ValueError("reviewed claim quantifier must be limited or universal")
    return {"action": _values(plan.get("action")), "object": _values(plan.get("object")),
            "polarity": plan["polarity"], "scope": {key: _values(value) for key, value in scope.items()},
            "rule_ids": frozenset(required), "quantifier": quantifier}


def match_claim(question, blueprint, constraints):
    action = blueprint["action"]
    obj = blueprint["object"]
    if not any(_phrase(action, term) or _phrase(blueprint["action_meaning"], term)
               for term in constraints["action"]):
        return "action_mismatch"
    if _DISJUNCTION.search(obj) or not any(_phrase(obj, term) for term in constraints["object"]):
        return "object_mismatch"
    if _UNIVERSAL.search(f"{blueprint['subject']} {obj}") and constraints["quantifier"] != "universal":
        return "quantifier_mismatch"
    polarity = "negative" if _NEGATION.search(f"{action} {obj}") else "positive"
    if polarity != constraints["polarity"]:
        return "polarity_mismatch"
    for field, terms in constraints["scope"].items():
        if field == "actor":
            found = any(blueprint["subject"].strip().casefold() == term.casefold() for term in terms)
        elif field == "timing":
            found = any(_phrase(f"{action} {obj}", term) for term in terms)
        else:
            opposite = {"origin": "destination", "destination": "origin"}.get(field)
            found = any(re.search(_LOCATION_CUES[field] + re.escape(term) + r"(?!\w)", question, re.I)
                        and not (opposite and re.search(
                            _LOCATION_CUES[opposite] + re.escape(term) + r"(?!\w)", question, re.I))
                        for term in terms)
        if not found:
            return f"{field}_unverified"
    return "matched"

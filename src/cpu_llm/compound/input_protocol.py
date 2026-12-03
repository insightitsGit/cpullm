"""Input Intelligence Protocol (Design 06).

An optional model may *interpret* a prompt. It returns a structured envelope,
never a user-facing answer. This module defines the versioned request/response
envelopes and the CPU validator that decides whether an interpretation may be
used. Anything that changes numbers, units, negation or user constraints, or
references text that is not in the prompt, is rejected; the deterministic parser
is then used instead. Model confidence is recorded but never treated as evidence,
and suggestions never authorize execution or data access.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Mapping

from cpu_llm.compound.domains import IntelligenceDomain
from cpu_llm.compound.schemas import text_sha256

INPUT_SCHEMA = "input-intelligence-v1"
MAX_INPUT_CHARS = 8000
MAX_LIST_ITEMS = 24
MAX_ITEM_CHARS = 600

KNOWN_INTENTS = frozenset({
    "factual", "strict_lookup", "math", "inference", "comparison", "document", "frontier", "deepen", "invention",
    "cross_domain", "research", "arithmetic", "nammade", "discovery_synthesis", "finance", "healthcare", "conversation", "unknown",
})

RESPONSE_FIELDS: Mapping[str, type] = {
    "schema_version": str, "request_id": str, "normalized_input": str, "correction_spans": list,
    "intents": list, "objectives": list, "entities": list, "relationships": list, "subquestions": list,
    "constraints": list, "assumptions": list, "ambiguities": list, "missing_information": list,
    "suggested_domains": list, "rationale": str, "confidence": (int, float),
}


@dataclass(frozen=True)
class InterpretationRequest:
    request_id: str
    original_input: str
    allowed_capabilities: tuple[Mapping[str, Any], ...]
    locale: str = "en"
    context_budget: int = 2000
    schema_version: str = INPUT_SCHEMA

    @property
    def response_schema(self) -> dict[str, Any]:
        return dict(schema=INPUT_SCHEMA, required=sorted(RESPONSE_FIELDS), intents=sorted(KNOWN_INTENTS),
                    domains=sorted(d.value for d in IntelligenceDomain),
                    correction_span={"start": "int", "end": "int", "original": "str", "replacement": "str"},
                    entity={"text": "str", "start": "int", "end": "int"})

    def envelope(self) -> dict[str, Any]:
        return dict(schema_version=self.schema_version, request_id=self.request_id,
                    original_input=self.original_input, locale=self.locale,
                    allowed_capabilities=[dict(capability_id=c["capability_id"], description=c["description"],
                                               task_types=c["task_types"]) for c in self.allowed_capabilities],
                    response_schema=self.response_schema, context_budget=self.context_budget)


@dataclass(frozen=True)
class Interpretation:
    request_id: str
    original_input: str
    original_sha256: str
    normalized_input: str
    intents: tuple[str, ...]
    subquestions: tuple[str, ...] = ()
    entities: tuple[Mapping[str, Any], ...] = ()
    constraints: tuple[str, ...] = ()
    assumptions: tuple[str, ...] = ()
    ambiguities: tuple[str, ...] = ()
    missing_information: tuple[str, ...] = ()
    suggested_domains: tuple[str, ...] = ()
    correction_spans: tuple[Mapping[str, Any], ...] = ()
    rationale: str = ""
    model_confidence: float | None = None   # recorded only; not calibrated evidence
    source: str = "deterministic"           # deterministic | external:<provider>
    needs_clarification: bool = False
    rejection_reasons: tuple[str, ...] = field(default=())

    def public(self) -> dict[str, Any]:
        return dict(schema=INPUT_SCHEMA, source=self.source, original_sha256=self.original_sha256,
                    normalized_input=self.normalized_input, intents=list(self.intents),
                    subquestions=list(self.subquestions), constraints=list(self.constraints),
                    ambiguities=list(self.ambiguities), missing_information=list(self.missing_information),
                    suggested_domains=list(self.suggested_domains), model_confidence=self.model_confidence,
                    needs_clarification=self.needs_clarification,
                    rejection_reasons=list(self.rejection_reasons))


_NUM = re.compile(r"[-+]?\d+(?:[.,]\d+)*")
_NEG = re.compile(r"\b(?:not|no|never|without|except|exclude|excluding|neither|nor|none)\b|n't", re.I)
_UNIT = re.compile(r"(?<=\d)\s*(%|[a-zA-Zµ°]{1,5})\b")


class ValidationFailure(ValueError):
    pass


def validate_interpretation(request: InterpretationRequest, response: Any, *, source: str) -> Interpretation:
    """Validate an untrusted interpretation envelope. Raises ``ValidationFailure`` on any defect."""
    if not isinstance(response, Mapping):
        raise ValidationFailure("response is not an object")
    unknown = set(response) - set(RESPONSE_FIELDS)
    if unknown:
        raise ValidationFailure("unknown fields: " + ", ".join(sorted(map(str, unknown))))
    for name, kind in RESPONSE_FIELDS.items():
        if name not in response:
            raise ValidationFailure(f"missing field {name}")
        value = response[name]
        if isinstance(value, bool) or not isinstance(value, kind):
            raise ValidationFailure(f"{name} has the wrong type")
        if isinstance(value, list):
            if len(value) > MAX_LIST_ITEMS:
                raise ValidationFailure(f"{name} has too many items")
            for item in value:
                if isinstance(item, str) and len(item) > MAX_ITEM_CHARS:
                    raise ValidationFailure(f"{name} item too long")
    if response["schema_version"] != INPUT_SCHEMA:
        raise ValidationFailure("schema version mismatch")
    if response["request_id"] != request.request_id:
        raise ValidationFailure("response is not bound to this request")
    original = request.original_input
    normalized = response["normalized_input"]
    if not normalized.strip() or len(normalized) > max(MAX_INPUT_CHARS, 2 * len(original) + 200):
        raise ValidationFailure("normalized input is empty or too long")
    confidence = float(response["confidence"])
    if not 0.0 <= confidence <= 1.0:
        raise ValidationFailure("confidence must be between 0 and 1")
    intents = tuple(response["intents"])
    if not intents or any(not isinstance(i, str) or i not in KNOWN_INTENTS for i in intents):
        raise ValidationFailure("unknown intent")
    domains = tuple(response["suggested_domains"])
    valid_domains = {d.value for d in IntelligenceDomain}
    if any(d not in valid_domains for d in domains):
        raise ValidationFailure("unknown domain")
    # Every original number must survive normalization (corrections cannot alter values).
    if sorted(_NUM.findall(original)) != sorted(_NUM.findall(normalized)):
        raise ValidationFailure("numbers changed")
    if len(_NEG.findall(normalized)) < len(_NEG.findall(original)):
        raise ValidationFailure("negation or exclusion dropped")
    if sorted(u.casefold() for u in _UNIT.findall(original)) != sorted(u.casefold() for u in _UNIT.findall(normalized)):
        raise ValidationFailure("units changed")
    spans = []
    for span in response["correction_spans"]:
        if not isinstance(span, Mapping) or set(span) != {"start", "end", "original", "replacement"}:
            raise ValidationFailure("malformed correction span")
        start, end = span["start"], span["end"]
        if not (isinstance(start, int) and isinstance(end, int) and 0 <= start < end <= len(original)):
            raise ValidationFailure("correction span out of range")
        if original[start:end] != span["original"]:
            raise ValidationFailure("correction span does not match the prompt")
        if _NUM.search(span["original"]) or _NUM.search(str(span["replacement"])):
            raise ValidationFailure("corrections may not touch numbers")
        spans.append(dict(span))
    entities = []
    for entity in response["entities"]:
        if not isinstance(entity, Mapping) or not isinstance(entity.get("text"), str):
            raise ValidationFailure("malformed entity")
        text = entity["text"]
        if text.casefold() not in original.casefold() and text.casefold() not in normalized.casefold():
            raise ValidationFailure("entity is not in the prompt")
        entities.append(dict(text=text))
    lists = {name: tuple(str(item) for item in response[name] if isinstance(item, str))
             for name in ("subquestions", "constraints", "assumptions", "ambiguities", "missing_information")}
    for constraint in lists["constraints"]:
        for number in _NUM.findall(constraint):
            if number not in original:
                raise ValidationFailure("constraint introduces a number absent from the prompt")
    return Interpretation(
        request_id=request.request_id, original_input=original, original_sha256=text_sha256(original),
        normalized_input=normalized, intents=intents, entities=tuple(entities), suggested_domains=domains,
        correction_spans=tuple(spans), rationale=response["rationale"][:MAX_ITEM_CHARS],
        model_confidence=confidence, source=source, needs_clarification=bool(lists["ambiguities"]),
        **lists)


def deterministic_interpretation(request_id: str, text: str) -> Interpretation:
    """CPU-only interpretation using the existing classifiers. Always available."""
    from cpu_llm.compound.intent import classify_intents

    intents, subquestions = classify_intents(text)
    return Interpretation(request_id=request_id, original_input=text, original_sha256=text_sha256(text),
                          normalized_input=text, intents=tuple(intents), subquestions=tuple(subquestions),
                          source="deterministic")

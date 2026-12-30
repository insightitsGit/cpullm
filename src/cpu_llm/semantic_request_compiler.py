"""Conservative deterministic compiler from user text to semantic-request-ir-v1.

The compiler is an interpreter, not a router. It masks quoted/fenced material,
preserves source offsets, and abstains when a request is too ambiguous to
compile safely. It performs no retrieval, I/O, model calls, or index writes.
"""
from __future__ import annotations

import hashlib
import re
from typing import Any

from cpu_llm.semantic_request_ir import SemanticRequest, SemanticTask

MAX_REQUEST_CHARS = 32000
MAX_TASKS = 8
MAX_TASK_CHARS = 1000

# Mask source material that describes instructions rather than issuing them.
_MASK = re.compile(
    r"```[\s\S]*?```|~~~[\s\S]*?~~~|"
    r"`[^\n]*?`|“[^”\n]*”|‘[^’\n]*’|"
    r'"[^"\n]*"|(?<!\w)\'[^\'\n]*\'(?!\w)'
)
_BOUNDARY = re.compile(
    r"(?<=[?;])\s+|(?<=[.!])\s+|"
    r",\s*then\s+(?=(?:please\s+)?(?:compare|summari[sz]e|explain|list|"
    r"research|investigate|calculate|compute|write|draft|frontier|deepen)\b)|"
    r"\s+and then\s+(?=(?:please\s+)?(?:compare|summari[sz]e|explain|list|"
    r"research|investigate|calculate|compute|write|draft|frontier|deepen)\b)",
    re.I,
)

_OPERATION_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("run", re.compile(r"^\s*(?:please\s+)?(?:run|execute|activate|invoke)\b", re.I)),
    ("cross_domain", re.compile(r"^\s*(?:crossdomain\s*:|.*\busing\s+kbs?\s*:)", re.I)),
    ("invention", re.compile(r"^\s*(?:please\s+)?create\s+a\s+new\s+concept\b", re.I)),
    ("document", re.compile(r"^\s*(?:please\s+)?(?:write|draft|create)\s+(?:a\s+|an\s+)?(?:detailed\s+)?(?:design\s+)?(?:document|memo|report|article)\b", re.I)),
    ("creative", re.compile(r"^\s*(?:please\s+)?(?:write|compose|imagine|tell\s+me\s+a\s+story)\b", re.I)),
    ("deep", re.compile(r"^\s*(?:please\s+)?(?:deep search|search all|search deeply|look everywhere)\b", re.I)),
    ("frontier", re.compile(r"^\s*(?:frontier\s*:|(?:discover|generate|find)\s+(?:new\s+|untested\s+)?hypotheses\b)", re.I)),
    ("deepen", re.compile(r"^\s*(?:deepen\s*:|check\s+(?:this|the)\s+hypothesis\b|examine\b.*\bhypothesis\b)", re.I)),
    ("research", re.compile(r"^\s*(?:please\s+)?(?:research|investigate|explore)\b|^\s*if\b[^.!?;]*?,\s*(?:please\s+)?(?:research|investigate|explore)\b|^\s*(?:you|we)\s+(?:must|should|may|can)\s+(?:research|investigate|explore)\b", re.I)),
    ("compare", re.compile(r"^\s*(?:please\s+)?(?:compare|contrast)\b|\bdifferences?\s+between\b", re.I)),
    ("summarize", re.compile(r"^\s*(?:please\s+)?(?:summari[sz]e|give\s+me\s+a\s+summary)\b", re.I)),
    ("explain", re.compile(r"^\s*(?:(?:please\s+)?(?:explain|describe)|(?:can|could|would)\s+you\s+explain|what\s+caused|why)\b", re.I)),
    ("list", re.compile(r"^\s*(?:please\s+)?(?:list|enumerate)\b", re.I)),
    ("sources", re.compile(r"\b(?:cite|citations?|sources)\b", re.I)),
    ("math", re.compile(r"^\s*(?:please\s+)?(?:calculate|compute|solve|differentiate|integrate)\b|\d\s*(?:[+*/^×÷-]|plus|minus|times|multiplied\s+by|divided\s+by)\s*\d", re.I)),
    ("derive", re.compile(r"^\s*(?:derive\s*:|(?:prove|disprove|show)\s+(?:that\s+)?\b)", re.I)),
    ("inference", re.compile(r"^\s*(?:please\s+)?infer\s+whether\b", re.I)),
    ("nammade", re.compile(r"^\s*nammade\s*:", re.I)),
    ("finance", re.compile(r"\b(?:ledger|journal\s+entries|balance\s+sheet|accounts?\s+payable|accounts?\s+receivable)\b", re.I)),
)

_CAPABILITY_MENTIONS = (
    ("frontier", re.compile(r"\bfrontier\b", re.I)),
    ("deepen", re.compile(r"\bdeepen\b", re.I)),
    ("research", re.compile(r"\bresearch\b", re.I)),
    ("compare", re.compile(r"\bcompar(?:e|ison)\b", re.I)),
    ("brief", re.compile(r"\bbrief\b", re.I)),
    ("math", re.compile(r"\bmath(?:ematics)?\b", re.I)),
    ("finance", re.compile(r"\bfinance\b", re.I)),
    ("document", re.compile(r"\bdocument\b", re.I)),
    ("invention", re.compile(r"\binvention\b", re.I)),
    ("nammade", re.compile(r"\bnammade\b", re.I)),
    ("derive", re.compile(r"\bderive\b", re.I)),
)
_UNRESOLVED = re.compile(r"\b(?:it|its|they|them|their|this|that|these|those|the previous request|the above)\b", re.I)
_CONDITION = re.compile(r"\b(?:if|unless|provided that|only if|in case)\b[^.!?;]*", re.I)
_EXCEPTION = re.compile(r"\b(?:except(?: for)?|unless|other than|excluding|with the exception of)\b[^.!?;]*", re.I)
_TEMPORAL = re.compile(
    r"\b(?:before|after|until|since|once|when|while|during|by\s+(?:tomorrow|today|\w+day)|"
    r"next\s+(?:week|month|year)|last\s+(?:week|month|year)|currently|previously|later)\b[^.!?;]*",
    re.I,
)
_RELATIONS = re.compile(
    r"\b(?:causes?|because|leads? to|results? in|depends? on|requires?|prevents?|"
    r"contains?|located in|part of|before|after|supports?|contradicts?)\b",
    re.I,
)
_ENTITY = re.compile(r"\b(?:about|regarding|concerning|between|for)\s+([A-Z][\w.-]*(?:\s+[A-Z][\w.-]*){0,3})")


def _masked(text: str) -> str:
    return _MASK.sub(lambda match: re.sub(r"[^\n]", " ", match.group(0)), text)


def _split(masked: str) -> list[tuple[int, int, bool]]:
    """Return segment ranges and whether a sequential connector preceded them."""
    ranges: list[tuple[int, int, bool]] = []
    cursor = 0
    sequential_next = False
    for match in _BOUNDARY.finditer(masked):
        if match.start() > cursor:
            ranges.append((cursor, match.start(), sequential_next))
        sequential_next = bool(re.search(r"\bthen\b", match.group(0), re.I))
        cursor = match.end()
    if cursor < len(masked):
        ranges.append((cursor, len(masked), sequential_next))
    return ranges


def _operation_candidates(text: str) -> tuple[str, ...]:
    # Strip only a leading negation marker for operation detection. Polarity is
    # recorded independently, so "Do not run Frontier" retains a negated run
    # operation rather than being mistaken for a factual question.
    operation_text = re.sub(
        r"^\s*(?:please\s+)?(?:do\s+not|don't|never|avoid|refrain\s+from|not\s+to)\s+",
        "",
        text,
        flags=re.I,
    )
    found = []
    for operation, pattern in _OPERATION_RULES:
        if pattern.search(operation_text):
            found.append(operation)
    if "document" in found and "creative" in found:
        found.remove("creative")
    if not found and re.match(r"^\s*(?:what|where|when|who|which|how|is|are|does|do|can|could|would)\b", text, re.I):
        found.append("factual")
    return tuple(found)


def _polarity(text: str) -> str:
    if re.match(
        r"^\s*(?:please\s+)?(?:do\s+not|don't|never|avoid|refrain\s+from|"
        r"not\s+to)\b", text, re.I
    ):
        return "negated"
    return "affirmed"


def _modality(text: str, conditional: tuple[str, ...]) -> str:
    if conditional:
        return "conditional"
    if re.match(r"^\s*(?:can|could|would|will)\s+you\b", text, re.I) or text.rstrip().endswith("?"):
        return "interrogative"
    if re.search(r"\b(?:must|shall|required to|have to)\b", text, re.I):
        return "obligatory"
    if re.search(r"\b(?:may|permitted to|allowed to)\b", text, re.I):
        return "permissive"
    if re.search(r"\bshould\b", text, re.I):
        return "advisory"
    if re.match(r"^\s*(?:please\s+)?(?:run|execute|compare|summari[sz]e|explain|list|"
                r"research|investigate|calculate|compute|write|draft|frontier|deepen|deep search|search all|search deeply|look everywhere|find|examine)\b", text, re.I):
        return "imperative"
    return "descriptive"


def compile_semantic_request(prompt: Any) -> SemanticRequest:
    """Compile prompt text into an immutable typed IR; never executes a capability."""
    raw = prompt if isinstance(prompt, str) else ""
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    if not isinstance(prompt, str):
        return SemanticRequest(status="invalid", source_sha256=digest, reason="input_not_text")
    if not raw.strip():
        return SemanticRequest(status="abstain", source_sha256=digest, reason="empty_request")
    if len(raw) > MAX_REQUEST_CHARS:
        return SemanticRequest(status="abstain", source_sha256=digest, reason="request_too_long")

    masked = _masked(raw)
    tasks: list[SemanticTask] = []
    previous_id: str | None = None
    for start, end, sequential in _split(masked):
        left, right = start, end
        while left < right and raw[left].isspace():
            left += 1
        while right > left and raw[right - 1].isspace():
            right -= 1
        if left >= right:
            continue
        original_text = raw[left:right]
        visible_text = masked[left:right]
        if not visible_text.strip():
            continue
        if len(original_text) > MAX_TASK_CHARS:
            return SemanticRequest(status="abstain", source_sha256=digest, reason="task_too_long")
        conditions = tuple(m.group(0).strip() for m in _CONDITION.finditer(visible_text))
        exceptions = tuple(m.group(0).strip() for m in _EXCEPTION.finditer(visible_text))
        temporal = tuple(m.group(0).strip() for m in _TEMPORAL.finditer(visible_text))
        operations = _operation_candidates(visible_text)
        unresolved = tuple(dict.fromkeys(m.group(0).casefold() for m in _UNRESOLVED.finditer(visible_text)))
        # A pronoun is only considered unresolved when no explicit named target is
        # present in the same task. This is intentionally conservative.
        entities = tuple(dict.fromkeys(m.group(1).strip() for m in _ENTITY.finditer(visible_text)))
        if entities:
            unresolved = ()
        if re.search(r"\bthis hypothesis\b[^.!?;]*:", visible_text, re.I):
            unresolved = tuple(item for item in unresolved if item != "this")
        mentions = tuple(name for name, pattern in _CAPABILITY_MENTIONS if pattern.search(visible_text))
        relations = tuple(dict.fromkeys(m.group(0).casefold() for m in _RELATIONS.finditer(visible_text)))
        task_id = f"q{len(tasks) + 1}"
        dependencies = (previous_id,) if sequential and previous_id else ()
        tasks.append(SemanticTask(
            task_id=task_id,
            text=original_text,
            source_span=(left, right),
            operations=operations,
            polarity=_polarity(visible_text),
            modality=_modality(visible_text, conditions),
            conditions=conditions,
            exceptions=exceptions,
            temporal_constraints=temporal,
            capability_mentions=mentions,
            unresolved_references=unresolved,
            entity_mentions=entities,
            relation_cues=relations,
            depends_on=dependencies,
        ))
        previous_id = task_id

    if not tasks:
        return SemanticRequest(status="abstain", source_sha256=digest, reason="no_unquoted_request")
    if len(tasks) > MAX_TASKS:
        return SemanticRequest(status="abstain", source_sha256=digest, reason="too_many_tasks")
    if any(task.unresolved_references for task in tasks):
        return SemanticRequest(status="abstain", source_sha256=digest, reason="unresolved_reference")
    if not any(task.operations for task in tasks):
        return SemanticRequest(status="abstain", source_sha256=digest, reason="no_supported_operation")
    return SemanticRequest(status="compiled", source_sha256=digest, tasks=tuple(tasks))

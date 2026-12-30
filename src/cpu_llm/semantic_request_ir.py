"""Versioned, immutable intermediate representation for semantic request compilation.

This IR records interpretation only. It grants no execution, retrieval, or write
authority and is deliberately separate from post-engine SUN proof receipts.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

SEMANTIC_REQUEST_SCHEMA = "semantic-request-ir-v1"
REQUEST_STATUSES = frozenset({"compiled", "abstain", "invalid"})
POLARITIES = frozenset({"affirmed", "negated", "unknown"})
MODALITIES = frozenset({
    "imperative", "interrogative", "conditional", "obligatory",
    "permissive", "advisory", "descriptive", "unknown",
})


@dataclass(frozen=True)
class SemanticTask:
    task_id: str
    text: str
    source_span: tuple[int, int]
    operations: tuple[str, ...] = ()
    polarity: str = "affirmed"
    modality: str = "unknown"
    conditions: tuple[str, ...] = ()
    exceptions: tuple[str, ...] = ()
    temporal_constraints: tuple[str, ...] = ()
    capability_mentions: tuple[str, ...] = ()
    unresolved_references: tuple[str, ...] = ()
    entity_mentions: tuple[str, ...] = ()
    relation_cues: tuple[str, ...] = ()
    depends_on: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.task_id or not isinstance(self.text, str):
            raise ValueError("task_id and text are required")
        start, end = self.source_span
        if start < 0 or end < start:
            raise ValueError("source_span must be a non-negative ordered pair")
        if self.polarity not in POLARITIES:
            raise ValueError("unsupported polarity")
        if self.modality not in MODALITIES:
            raise ValueError("unsupported modality")
        if self.task_id in self.depends_on:
            raise ValueError("a task cannot depend on itself")

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "text": self.text,
            "source_span": list(self.source_span),
            "operations": list(self.operations),
            "polarity": self.polarity,
            "modality": self.modality,
            "conditions": list(self.conditions),
            "exceptions": list(self.exceptions),
            "temporal_constraints": list(self.temporal_constraints),
            "capability_mentions": list(self.capability_mentions),
            "unresolved_references": list(self.unresolved_references),
            "entity_mentions": list(self.entity_mentions),
            "relation_cues": list(self.relation_cues),
            "depends_on": list(self.depends_on),
        }


@dataclass(frozen=True)
class SemanticRequest:
    status: str
    source_sha256: str
    tasks: tuple[SemanticTask, ...] = ()
    reason: str | None = None
    schema: str = SEMANTIC_REQUEST_SCHEMA
    deterministic: bool = True

    def __post_init__(self) -> None:
        if self.schema != SEMANTIC_REQUEST_SCHEMA:
            raise ValueError("unsupported semantic request schema")
        if self.status not in REQUEST_STATUSES:
            raise ValueError("unsupported request status")
        if self.status == "compiled" and not self.tasks:
            raise ValueError("compiled requests must contain at least one task")
        if self.status != "compiled" and self.tasks:
            raise ValueError("abstained/invalid requests cannot contain executable task plans")
        ids = [task.task_id for task in self.tasks]
        if len(ids) != len(set(ids)):
            raise ValueError("task ids must be unique")
        known = set(ids)
        for task in self.tasks:
            if any(dep not in known for dep in task.depends_on):
                raise ValueError("task dependency refers to an unknown task")

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema": self.schema,
            "status": self.status,
            "source_sha256": self.source_sha256,
            "deterministic": self.deterministic,
            "reason": self.reason,
            "tasks": [task.to_dict() for task in self.tasks],
        }


def validate_semantic_request(value: Mapping[str, Any]) -> SemanticRequest:
    """Validate an untrusted mapping without silently accepting unknown fields."""
    if not isinstance(value, Mapping):
        raise TypeError("semantic request must be a mapping")
    allowed = {"schema", "status", "source_sha256", "deterministic", "reason", "tasks"}
    if set(value) - allowed:
        raise ValueError("semantic request contains unknown top-level fields")
    raw_tasks = value.get("tasks", ())
    if not isinstance(raw_tasks, (list, tuple)):
        raise ValueError("tasks must be a list")
    tasks = []
    task_fields = {
        "task_id", "text", "source_span", "operations", "polarity", "modality",
        "conditions", "exceptions", "temporal_constraints", "capability_mentions",
        "unresolved_references", "entity_mentions", "relation_cues", "depends_on",
    }
    for raw in raw_tasks:
        if not isinstance(raw, Mapping) or set(raw) - task_fields:
            raise ValueError("task contains unknown fields or is not a mapping")
        span = raw.get("source_span")
        if not isinstance(span, (list, tuple)) or len(span) != 2:
            raise ValueError("task source_span must contain two offsets")
        tuple_fields = task_fields - {"task_id", "text", "source_span", "polarity", "modality"}
        kwargs = {key: tuple(raw.get(key, ())) for key in tuple_fields}
        tasks.append(SemanticTask(
            task_id=str(raw.get("task_id", "")),
            text=raw.get("text", ""),
            source_span=(int(span[0]), int(span[1])),
            polarity=raw.get("polarity", "affirmed"),
            modality=raw.get("modality", "unknown"),
            **kwargs,
        ))
    return SemanticRequest(
        status=value.get("status", "invalid"),
        source_sha256=str(value.get("source_sha256", "")),
        tasks=tuple(tasks),
        reason=value.get("reason"),
        schema=value.get("schema", ""),
        deterministic=bool(value.get("deterministic", False)),
    )

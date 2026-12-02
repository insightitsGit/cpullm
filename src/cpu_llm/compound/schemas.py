"""Versioned contracts shared by every compound intelligence engine (Design 06).

The contracts are plain frozen dataclasses so they serialize deterministically and
cannot be mutated by an engine after the orchestrator has recorded them.
Credentials never appear in any of these records: an adapter resolves its own
credential reference inside the provider boundary.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import asdict, dataclass, field, fields, is_dataclass
from enum import Enum
from typing import Any, Iterable, Mapping

SCHEMA_VERSION = "compound-v1"
TASK_SCHEMA = "compound-task-v1"
RESULT_SCHEMA = "compound-result-v1"
CLAIM_SCHEMA = "compound-claim-v1"


class UnknownStatus(ValueError):
    """A node returned a status this schema version does not define."""


class EpistemicStatus(str, Enum):
    """What kind of support a claim has. Ordering is not a truth probability."""

    SUPPORTED = "supported"                      # exact source span supports it
    PARTIALLY_SUPPORTED = "partially_supported"  # some clauses supported; never published as a whole
    COMPUTED_VERIFIED = "computed_verified"      # exact independent calculation
    COMPUTED_APPROXIMATE = "computed_approximate"
    DERIVED = "derived"                          # replayable rule proof from supported premises
    CONTRADICTED = "contradicted"
    CONFLICTING_EVIDENCE = "conflicting_evidence"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    UNVERIFIED_HYPOTHESIS = "unverified_hypothesis"
    EXTERNAL_UNVERIFIED = "external_unverified"
    REVIEW_REQUIRED = "review_required"
    INVALID = "invalid"

    @property
    def publishable_as_fact(self) -> bool:
        return self in PUBLISHABLE_FACT_STATUSES


PUBLISHABLE_FACT_STATUSES = frozenset({
    EpistemicStatus.SUPPORTED, EpistemicStatus.COMPUTED_VERIFIED,
    EpistemicStatus.COMPUTED_APPROXIMATE, EpistemicStatus.DERIVED,
})

# Existing CPU-LLM ``answer_status`` values mapped explicitly. Anything else is rejected.
LEGACY_STATUS_MAP: Mapping[str, EpistemicStatus | None] = {
    "answered": EpistemicStatus.SUPPORTED,
    "evidence_quote": EpistemicStatus.SUPPORTED,
    "derived_inference": EpistemicStatus.DERIVED,
    "computed": EpistemicStatus.COMPUTED_VERIFIED,
    "computed_approximate": EpistemicStatus.COMPUTED_APPROXIMATE,
    "unverified": EpistemicStatus.INVALID,
    "hypotheses": EpistemicStatus.UNVERIFIED_HYPOTHESIS,
    "shortage": EpistemicStatus.UNVERIFIED_HYPOTHESIS,
    "research_question": EpistemicStatus.UNVERIFIED_HYPOTHESIS,
    "deepened": EpistemicStatus.UNVERIFIED_HYPOTHESIS,
    "insufficient_evidence": EpistemicStatus.INSUFFICIENT_EVIDENCE,
    "unsupported": EpistemicStatus.INSUFFICIENT_EVIDENCE,
    "conflicting": EpistemicStatus.CONFLICTING_EVIDENCE,
    "contradicted": EpistemicStatus.CONTRADICTED,
    "external_unverified": EpistemicStatus.EXTERNAL_UNVERIFIED,
    # Statuses that carry no claim at all.
    "needs_clarification": None, "partial": None, "unavailable": None, "blocked": None,
    "conversation": None, "cancelled": None, "confirmation_required": None, "not_found": None,
    "deleted": None, "review_required": EpistemicStatus.REVIEW_REQUIRED,
}


def epistemic_from_legacy(answer_status: str) -> EpistemicStatus | None:
    """Map an existing node status. Unknown values raise instead of guessing."""
    if answer_status not in LEGACY_STATUS_MAP:
        raise UnknownStatus(f"unknown answer_status {answer_status!r}")
    return LEGACY_STATUS_MAP[answer_status]


class TaskState(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"
    CANCELLED = "cancelled"
    BLOCKED = "blocked"
    TIMED_OUT = "timed_out"
    BUDGET_EXHAUSTED = "budget_exhausted"


class ReceiptStatus(str, Enum):
    OK = "ok"
    UNSUPPORTED = "unsupported"
    BLOCKED = "blocked"
    INCOMPLETE = "incomplete"
    FAILED = "failed"
    TIMED_OUT = "timed_out"
    CANCELLED = "cancelled"
    BUDGET_EXHAUSTED = "budget_exhausted"


def canonical_json(value: Any) -> str:
    """Stable JSON used for every digest. Rejects NaN and infinities."""
    return json.dumps(to_plain(value), sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False)


def digest(value: Any, *, length: int = 16) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()[:length]


def text_sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def to_plain(value: Any) -> Any:
    """Convert dataclasses, enums, sets and tuples to JSON-compatible values."""
    if is_dataclass(value) and not isinstance(value, type):
        return {f.name: to_plain(getattr(value, f.name)) for f in fields(value) if not f.name.startswith("_")}
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, Mapping):
        return {str(k): to_plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_plain(v) for v in value]
    if isinstance(value, (set, frozenset)):
        return sorted(to_plain(v) for v in value)
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError("non-finite number in a compound record")
    return value


@dataclass(frozen=True)
class EvidenceRef:
    """An exact source span. ``evidence_id`` is stable for the same span."""

    document_id: str
    quote: str
    start: int | None = None
    end: int | None = None
    chunk_sha256: str | None = None
    source_class: str = "source_statement"
    evidence_id: str = ""

    def __post_init__(self) -> None:
        if not self.document_id:
            raise ValueError("evidence needs a document_id")
        if not self.evidence_id:
            object.__setattr__(self, "evidence_id", "ev-" + digest(
                [self.document_id, self.start, self.end, self.chunk_sha256, self.quote], length=14))

    @staticmethod
    def from_citation(item: Mapping[str, Any], *, source_class: str | None = None) -> "EvidenceRef":
        return EvidenceRef(
            document_id=str(item.get("document_id") or ""),
            quote=citation_text(item),
            start=item.get("start") if isinstance(item.get("start"), int) else None,
            end=item.get("end") if isinstance(item.get("end"), int) else None,
            chunk_sha256=item.get("chunk_sha256") if isinstance(item.get("chunk_sha256"), str) else None,
            source_class=source_class or str(item.get("qualification") or "source_statement"),
        )


def citation_text(item: Mapping[str, Any]) -> str:
    """The cited sentence of a legacy evidence item. The pipeline uses ``span``; other routes ``quote``/``text``."""
    for key in ("quote", "span", "text", "excerpt"):
        value = item.get(key)
        if isinstance(value, str) and value.strip():
            return value
    return ""


@dataclass(frozen=True)
class Provenance:
    """Who produced a record and from what. Survives every reasoning stage."""

    origin: str                       # capability id or provider instance id
    origin_version: str
    task_id: str
    snapshot_id: str | None = None
    parent_ids: tuple[str, ...] = ()
    transformation: str = "produced"  # produced, normalized, recombined, verified, rendered ...
    model: str | None = None          # external provider model, when any


_NUMBER = re.compile(r"(?<![\w.])[-+]?\d+(?:[.,]\d+)*(?:\.\d+)?(?:\s*%)?")
_NEGATION = re.compile(r"\b(?:not|no|never|neither|nor|without|cannot|none)\b|n't", re.I)
_MODAL = re.compile(r"\b(?:may|might|could|would|should|possibly|likely|perhaps|suggests?)\b", re.I)


def normalize_proposition(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9%.]+", text.casefold())).strip(" .")


@dataclass(frozen=True)
class Claim:
    """One atomic proposition with explicit support. Never a bare sentence."""

    text: str
    status: EpistemicStatus
    provenance: Provenance
    subject: str | None = None
    predicate: str | None = None
    object: str | None = None
    polarity: str = "positive"          # positive | negative
    modality: str = "asserted"          # asserted | hedged | hypothetical
    quantities: tuple[str, ...] = ()
    conditions: tuple[str, ...] = ()
    scope: str | None = None
    evidence: tuple[EvidenceRef, ...] = ()
    proof_ids: tuple[str, ...] = ()
    dependencies: tuple[str, ...] = ()
    span: tuple[int, int] | None = None  # offsets in the producing text
    claim_id: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.status, EpistemicStatus):
            object.__setattr__(self, "status", EpistemicStatus(self.status))
        if self.polarity not in ("positive", "negative"):
            raise ValueError("polarity must be positive or negative")
        if self.status.publishable_as_fact and self.status is EpistemicStatus.SUPPORTED and not self.evidence:
            raise ValueError("a supported claim needs at least one evidence reference")
        if not self.claim_id:
            object.__setattr__(self, "claim_id", "cl-" + digest(
                [normalize_proposition(self.text), self.polarity, self.provenance.origin], length=14))

    @staticmethod
    def surface_features(text: str) -> dict[str, Any]:
        """Polarity, modality and quantities preserved for comparison and rendering checks."""
        return dict(
            polarity="negative" if _NEGATION.search(text) else "positive",
            modality="hedged" if _MODAL.search(text) else "asserted",
            quantities=tuple(m.group(0).replace(" ", "") for m in _NUMBER.finditer(text)),
        )

    def with_status(self, status: EpistemicStatus, *, evidence: Iterable[EvidenceRef] | None = None,
                    transformation: str = "verified") -> "Claim":
        values = {f.name: getattr(self, f.name) for f in fields(self)}
        values.update(status=status, claim_id=self.claim_id,
                      provenance=Provenance(**{**asdict_shallow(self.provenance), "transformation": transformation,
                                               "parent_ids": tuple(dict.fromkeys(
                                                   (*self.provenance.parent_ids, self.claim_id)))}))
        if evidence is not None:
            values["evidence"] = tuple(evidence)
        return Claim(**values)


def asdict_shallow(record: Any) -> dict[str, Any]:
    return {f.name: getattr(record, f.name) for f in fields(record)}


@dataclass(frozen=True)
class TaskEnvelope:
    """A unit of work for one capability. Never carries credentials."""

    task_id: str
    capability_id: str
    goal: str
    typed_input: Mapping[str, Any] = field(default_factory=dict)
    parent_id: str | None = None
    dependencies: tuple[str, ...] = ()
    snapshot_id: str | None = None
    evidence_refs: tuple[str, ...] = ()
    priority: int = 100
    policy_ref: str | None = None
    origin: str = "plan"             # plan | follow_up
    schema_version: str = TASK_SCHEMA

    def __post_init__(self) -> None:
        text = canonical_json(self.typed_input)
        if re.search(r'"(?:api_key|token|secret|password|authorization)"\s*:', text, re.I):
            raise ValueError("task envelopes must not carry credentials")

    @property
    def fingerprint(self) -> str:
        """Identical work has an identical fingerprint (used to reject repeats)."""
        return digest([self.capability_id, self.typed_input, sorted(self.evidence_refs)])


@dataclass
class NodeReceipt:
    """What one capability returned for one task. Always produced, even on failure."""

    task_id: str
    capability_id: str
    capability_version: str
    status: ReceiptStatus
    claims: list[Claim] = field(default_factory=list)
    evidence: list[EvidenceRef] = field(default_factory=list)
    typed_output: dict[str, Any] = field(default_factory=dict)
    assumptions: list[str] = field(default_factory=list)
    uncertainty: str | None = None
    answer_status: str | None = None
    text: str = ""
    usage: dict[str, Any] = field(default_factory=dict)
    errors: list[dict[str, str]] = field(default_factory=list)
    duration_ms: float = 0.0
    complete: bool = True
    stop_reason: str | None = None
    schema_version: str = RESULT_SCHEMA
    # The original node response. Kept in memory for rendering; never serialized into traces.
    _legacy: dict[str, Any] | None = field(default=None, repr=False, compare=False)

    def summary(self) -> dict[str, Any]:
        """The replayable, credential-free part of the receipt."""
        return dict(
            task_id=self.task_id, capability_id=self.capability_id, capability_version=self.capability_version,
            status=self.status.value, answer_status=self.answer_status, complete=self.complete,
            stop_reason=self.stop_reason, claim_ids=[c.claim_id for c in self.claims],
            claim_statuses={c.claim_id: c.status.value for c in self.claims},
            evidence_ids=sorted({e.evidence_id for e in self.evidence}),
            errors=list(self.errors), usage=dict(self.usage),
        )


def failure_receipt(task: TaskEnvelope, version: str, status: ReceiptStatus, kind: str, message: str,
                    **extra: Any) -> NodeReceipt:
    return NodeReceipt(task_id=task.task_id, capability_id=task.capability_id, capability_version=version,
                       status=status, errors=[dict(kind=kind, message=message)], complete=False,
                       stop_reason=kind, **extra)


def record(value: Any) -> dict[str, Any]:
    """Public helper: a dataclass record as a JSON-compatible dict."""
    plain = to_plain(value)
    return plain if isinstance(plain, dict) else {"value": plain}


__all__ = [
    "SCHEMA_VERSION", "TASK_SCHEMA", "RESULT_SCHEMA", "CLAIM_SCHEMA", "EpistemicStatus", "UnknownStatus",
    "PUBLISHABLE_FACT_STATUSES", "LEGACY_STATUS_MAP", "epistemic_from_legacy", "TaskState", "ReceiptStatus",
    "EvidenceRef", "Provenance", "Claim", "TaskEnvelope", "NodeReceipt", "failure_receipt", "canonical_json",
    "digest", "text_sha256", "to_plain", "record", "normalize_proposition", "asdict",
]

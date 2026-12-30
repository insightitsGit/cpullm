"""Conservative read-only projection from validated SUN IR to retrieval intent."""
from __future__ import annotations
import hashlib
from dataclasses import dataclass
from typing import Any, Mapping
from cpu_llm.semantic_request_ir import SemanticRequest

SUN_RETRIEVAL_PROJECTION_SCHEMA = "sun-retrieval-projection-v1"
_SUPPORTED_RELATIONS = {"has": "has", "is_a": "is a", "lives_in": "lives in",
                        "has_color": "has color", "has_lifespan": "has lifespan", "causes": "causes"}
_ALLOWED_INTENTS = {"supported", "contradicting", "causal", "comparative", "descriptive"}

@dataclass(frozen=True)
class RetrievalRelationTarget:
    subject: str
    predicate: str
    object: str
    direction: str
    task_id: str
    provenance: str = "prompt_intent.requested"
    def to_dict(self) -> dict[str, str]:
        return {"kind": "relation", "subject": self.subject, "predicate": self.predicate,
                "object": self.object, "direction": self.direction, "task_id": self.task_id,
                "provenance": self.provenance}

@dataclass(frozen=True)
class RetrievalQueryVariant:
    text: str
    reason: str
    fields_used: tuple[str, ...]
    def to_dict(self) -> dict[str, Any]:
        return {"text": self.text, "reason": self.reason, "fields_used": list(self.fields_used)}

@dataclass(frozen=True)
class SUNRetrievalProjection:
    request_sha256: str
    status: str
    targets: tuple[RetrievalRelationTarget, ...] = ()
    query_variants: tuple[RetrievalQueryVariant, ...] = ()
    evidence_intents: tuple[str, ...] = ()
    constraints: tuple[str, ...] = ()
    abstention_reasons: tuple[str, ...] = ()
    schema: str = SUN_RETRIEVAL_PROJECTION_SCHEMA
    deterministic: bool = True
    def __post_init__(self) -> None:
        if self.schema != SUN_RETRIEVAL_PROJECTION_SCHEMA:
            raise ValueError("unsupported retrieval projection schema")
        if self.status not in {"ready", "partial", "abstain"}:
            raise ValueError("unsupported projection status")
        if self.status == "ready" and (not self.targets or not self.query_variants):
            raise ValueError("ready projection requires targets and query variants")
        if self.status == "abstain" and (self.targets or self.query_variants):
            raise ValueError("abstained projection cannot contain retrieval targets")
        if set(self.evidence_intents) - _ALLOWED_INTENTS:
            raise ValueError("unsupported evidence intent")
    def to_dict(self) -> dict[str, Any]:
        return {"schema": self.schema, "request_sha256": self.request_sha256,
                "status": self.status, "deterministic": self.deterministic,
                "targets": [x.to_dict() for x in self.targets],
                "query_variants": [x.to_dict() for x in self.query_variants],
                "evidence_intents": list(self.evidence_intents),
                "constraints": list(self.constraints),
                "abstention_reasons": list(self.abstention_reasons)}

def _abstain(request_hash: str, reason: str) -> SUNRetrievalProjection:
    return SUNRetrievalProjection(request_sha256=request_hash, status="abstain",
                                  abstention_reasons=(reason,))

def project_semantic_request(semantic_request: SemanticRequest, resolved_request: str,
                             prompt_intent: Mapping[str, Any] | None) -> SUNRetrievalProjection:
    """Project only a complete relation already recognized by prompt_intent."""
    if not isinstance(semantic_request, SemanticRequest):
        raise TypeError("semantic_request must be a validated SemanticRequest")
    if not isinstance(resolved_request, str):
        raise TypeError("resolved_request must be text")
    request_hash = hashlib.sha256(resolved_request.encode("utf-8")).hexdigest()
    if semantic_request.source_sha256 != request_hash:
        return _abstain(request_hash, "semantic_request_hash_mismatch")
    if semantic_request.status != "compiled" or not semantic_request.deterministic:
        return _abstain(request_hash, "semantic_request_not_compiled_deterministically")
    if len(semantic_request.tasks) != 1:
        return _abstain(request_hash, "compound_request_requires_task_level_projection")
    if not isinstance(prompt_intent, Mapping) or prompt_intent.get("schema") != "prompt-intent-v1":
        return _abstain(request_hash, "prompt_intent_missing_or_invalid")
    task = semantic_request.tasks[0]
    if task.polarity != "affirmed":
        return _abstain(request_hash, "negated_request_not_projected")
    if task.conditions or task.exceptions or task.temporal_constraints:
        return _abstain(request_hash, "scoped_request_not_projected")
    if task.unresolved_references:
        return _abstain(request_hash, "unresolved_reference")
    if task.modality not in {"interrogative", "imperative"}:
        return _abstain(request_hash, "unsupported_request_modality")
    requested = prompt_intent.get("requested")
    if not isinstance(requested, Mapping):
        return _abstain(request_hash, "no_explicit_prompt_intent_relation")
    relation, direction = requested.get("relation"), requested.get("direction")
    entity, obj = requested.get("entity"), requested.get("object")
    if relation not in _SUPPORTED_RELATIONS:
        return _abstain(request_hash, "unsupported_relation_predicate")
    cue_compatibility = {"has": {"have", "has"}, "causes": {"causes"}}
    expected_cues = cue_compatibility.get(relation)
    if expected_cues and task.relation_cues and not (set(task.relation_cues) & expected_cues):
        return _abstain(request_hash, "prompt_intent_semantic_disagreement")
    if direction != "subject" or not all(isinstance(v, str) and v.strip() for v in (entity, obj)):
        return _abstain(request_hash, "relation_subject_or_object_underspecified")
    subject, object_value = " ".join(entity.casefold().split()), " ".join(obj.casefold().split())
    task_text = " ".join(task.text.casefold().split())
    if subject not in task_text or object_value not in task_text:
        return _abstain(request_hash, "prompt_intent_arguments_not_grounded_in_task_text")
    predicate = _SUPPORTED_RELATIONS[relation]
    target = RetrievalRelationTarget(subject, predicate, object_value, direction, task.task_id)
    fields_used = ("prompt_intent.requested.relation", "prompt_intent.requested.direction",
                   "prompt_intent.requested.entity", "prompt_intent.requested.object")
    intents = ["supported"]
    if relation == "causes":
        intents.append("causal")
    if "compare" in task.operations:
        intents.append("comparative")
    return SUNRetrievalProjection(
        request_sha256=request_hash, status="ready", targets=(target,),
        query_variants=(RetrievalQueryVariant(f"{subject} {predicate} {object_value}",
            "complete_relation_from_existing_prompt_intent", fields_used),),
        evidence_intents=tuple(intents))

"""Versioned, non-authorizing mapping from semantic operations to registered CPULLM flag paths."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from cpu_llm.semantic_request_ir import SemanticRequest, SEMANTIC_REQUEST_SCHEMA

CAPABILITY_MAPPING_SCHEMA = "semantic-capability-proposals-v1"
CAPABILITY_MAPPING_VERSION = "sun-capability-map-v1"

# These are exact paths present in cpu_llm.flag_contract.FLAG_BINDINGS.
# A mapped path is still only a proposal; the existing contract remains authoritative.
OPERATION_TO_FLAG_PATH = {
    "frontier": ("request.frontier",),
    "deep": ("state.deep",),
    "deepen": ("request.deepen",),
    "compare": ("state.compare",),
    "summarize": ("state.summarize",),
    "explain": ("state.explain",),
    "list": ("state.list",),
    "sources": ("state.sources",),
    "math": ("state.math",),
    "derive": ("request.derive",),
    "inference": ("request.inference",),
    "finance": ("state.finance",),
    "document": ("request.document",),
    "creative": ("state.creative",),
    "invention": ("request.invent",),
    "nammade": ("request.nammade",),
    "cross_domain": ("request.cross_domain",),
}

RUN_MENTION_TO_FLAG_PATH = {
    "frontier": "request.frontier",
    "deep": "state.deep",
    "deepen": "request.deepen",
    "compare": "state.compare",
    "math": "state.math",
    "finance": "state.finance",
    "document": "request.document",
    "invention": "request.invent",
    "nammade": "request.nammade",
    "derive": "request.derive",
}


@dataclass(frozen=True)
class CapabilityProposal:
    proposal_id: str
    task_id: str
    operation: str
    flag_path: str
    eligible_for_consideration: bool
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "proposal_id": self.proposal_id,
            "task_id": self.task_id,
            "operation": self.operation,
            "flag_path": self.flag_path,
            "eligible_for_consideration": self.eligible_for_consideration,
            "reason": self.reason,
            "execution_authorized": False,
        }


def map_semantic_request(request: SemanticRequest) -> dict[str, Any]:
    """Produce registered flag-path proposals only; never authorize execution."""
    if not isinstance(request, SemanticRequest):
        raise TypeError("request must be a validated SemanticRequest")
    proposals: list[CapabilityProposal] = []
    for task in request.tasks:
        for operation in task.operations:
            flag_paths = OPERATION_TO_FLAG_PATH.get(operation, ())
            if operation == "run":
                flag_paths = tuple(dict.fromkeys(
                    RUN_MENTION_TO_FLAG_PATH[name] for name in task.capability_mentions
                    if name in RUN_MENTION_TO_FLAG_PATH
                ))
            for flag_path in flag_paths:
                if request.status != "compiled":
                    eligible, reason = False, "request_not_compiled"
                elif task.polarity == "negated":
                    eligible, reason = False, "negated_request"
                elif task.modality == "conditional":
                    eligible, reason = False, "conditional_request"
                elif task.modality in {"permissive", "advisory", "descriptive", "unknown"}:
                    eligible, reason = False, "non_directive_modality"
                elif task.unresolved_references:
                    eligible, reason = False, "unresolved_reference"
                else:
                    eligible, reason = True, "semantic_candidate_only"
                proposals.append(CapabilityProposal(
                    proposal_id=f"{task.task_id}:{operation}:{flag_path}",
                    task_id=task.task_id,
                    operation=operation,
                    flag_path=flag_path,
                    eligible_for_consideration=eligible,
                    reason=reason,
                ))

    return {
        "schema": CAPABILITY_MAPPING_SCHEMA,
        "mapping_version": CAPABILITY_MAPPING_VERSION,
        "source_schema": SEMANTIC_REQUEST_SCHEMA,
        "execution_authorized": False,
        "proposals": [proposal.to_dict() for proposal in proposals],
    }

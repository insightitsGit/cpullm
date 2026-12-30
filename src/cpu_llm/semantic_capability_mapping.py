"""Versioned, non-authorizing mapping from semantic operations to CPULLM capabilities."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from cpu_llm.semantic_request_ir import SemanticRequest, SEMANTIC_REQUEST_SCHEMA

CAPABILITY_MAPPING_SCHEMA = "semantic-capability-proposals-v1"
CAPABILITY_MAPPING_VERSION = "sun-capability-map-v1"

# Values are existing capability/flag identifiers. Proposals are not permissions.
OPERATION_TO_CAPABILITY = {
    "frontier": ("frontier",),
    "deepen": ("deepen",),
    "research": ("research",),
    "compare": ("compare",),
    "summarize": ("brief",),
    "explain": ("brief",),
    "list": ("brief",),
    "sources": ("brief",),
    "math": ("math",),
    "derive": ("derive",),
    "inference": ("inference",),
    "finance": ("finance",),
    "document": ("document_compose",),
    "creative": ("imagine",),
    "invention": ("taxonomy_invention",),
    "nammade": ("nammade_equilibrium",),
    "cross_domain": ("crossdomin",),
}

RUN_MENTION_TO_CAPABILITY = {
    "frontier": "frontier", "deepen": "deepen", "research": "research",
    "compare": "compare", "brief": "brief", "math": "math", "finance": "finance",
    "document": "document_compose", "invention": "taxonomy_invention",
    "nammade": "nammade_equilibrium", "derive": "derive",
}


@dataclass(frozen=True)
class CapabilityProposal:
    proposal_id: str
    task_id: str
    operation: str
    capability: str
    eligible_for_consideration: bool
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "proposal_id": self.proposal_id,
            "task_id": self.task_id,
            "operation": self.operation,
            "capability": self.capability,
            "eligible_for_consideration": self.eligible_for_consideration,
            "reason": self.reason,
            "execution_authorized": False,
        }


def map_semantic_request(request: SemanticRequest) -> dict[str, Any]:
    """Produce proposals only; guard, ACL, caller options and flag contract stay authoritative."""
    if not isinstance(request, SemanticRequest):
        raise TypeError("request must be a validated SemanticRequest")
    proposals: list[CapabilityProposal] = []
    for task in request.tasks:
        for operation in task.operations:
            capabilities = OPERATION_TO_CAPABILITY.get(operation, ())
            if operation == "run":
                capabilities = tuple(dict.fromkeys(
                    RUN_MENTION_TO_CAPABILITY[name] for name in task.capability_mentions
                    if name in RUN_MENTION_TO_CAPABILITY
                ))
            for capability in capabilities:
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
                    proposal_id=f"{task.task_id}:{operation}:{capability}",
                    task_id=task.task_id,
                    operation=operation,
                    capability=capability,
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

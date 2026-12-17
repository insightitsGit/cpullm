"""Opt-in internal reasoning tool registry. Caller supplies authorized evidence.

No automatic node routing, external execution, or authorization bypass.
"""
from dataclasses import dataclass
from types import MappingProxyType
from cpu_llm.inference import InferenceRequest
from cpu_llm.research_goal_inference import goal_deduce, verify_goal_receipt
from cpu_llm.research_spatial import spatial_deduce, verify_spatial
from cpu_llm.research_metric_spatial import metric_deduce, verify_metric
from cpu_llm.research_spatial_verifier import verify_metric_certificate
from cpu_llm.research_geometry import geometry_deduce, verify_geometry
from cpu_llm.research_transforms import transform_point, verify_transform
from cpu_llm.research_geometric_constraints import evaluate_geometry, verify_geometric

@dataclass(frozen=True)
class ReasoningTool:
    execute: object
    verify: object
    evidence_key: str | None
    verification_kind: str

def _goal(rows, request, *, scope=None, snapshot=None):
    if isinstance(request, dict):
        request = InferenceRequest(**request)
    return goal_deduce(rows, request, scope=scope, snapshot=snapshot)

TOOLS = MappingProxyType({
    "logical": ReasoningTool(_goal, verify_goal_receipt, "rows", "receipt_replay"),
    "directional": ReasoningTool(spatial_deduce, verify_spatial, "facts", "receipt_replay"),
    "metric": ReasoningTool(metric_deduce, verify_metric, "facts", "receipt_replay"),
    "geometry": ReasoningTool(geometry_deduce, verify_geometry, "facts", "receipt_replay"),
    "transform": ReasoningTool(transform_point, verify_transform, "facts", "receipt_replay"),
    "constraints": ReasoningTool(evaluate_geometry, verify_geometric, None, "receipt_replay"),
})

def list_tools():
    return tuple(sorted(TOOLS))

def invoke(name, **arguments):
    tool = TOOLS[name]
    receipt = tool.execute(**arguments)
    evidence = arguments[tool.evidence_key] if tool.evidence_key else None
    verified = tool.verify(receipt, evidence) if tool.evidence_key else tool.verify(receipt)
    independent = None
    if name == "metric" and receipt.get("verdict") == "ENTAILED_BY_RULES":
        independent = verify_metric_certificate(receipt, evidence)
    return dict(tool=name, registry_version=1, receipt=receipt,
                replay_verified=bool(verified), independent_certificate_verified=independent,
                verification_kind=tool.verification_kind)

"""Optional offline PrismCognition review of an assembled policy request."""
from prismcognition import build_default_orchestrator
from prismcognition.evidence.store import EvidenceStore


async def deliberate_expanded_policy(prepared):
    """Return a planning artifact alongside the original, unchanged payload."""
    payload = prepared["payload"]
    if payload["status"] in {"blocked", "unavailable", "unsupported"} or not payload["retrieved_passages"]:
        return {"status": "skipped", "prepared": prepared, "artifact": None}
    # Retrieved passages are context for planning. EvidenceStore rows are
    # claim-level judgments, so unreviewed passages must not seed that ledger.
    engine = build_default_orchestrator(
        live=False, evidence_store=EvidenceStore(snapshot_id="policy-planning-unreviewed"),
    )
    artifact = await engine.deliberate(prepared["prompt"], risk_level="LOW", emit_recommendation=False)
    return {"status": "unverified_planning", "prepared": prepared,
            "artifact": artifact.model_dump(mode="json")}

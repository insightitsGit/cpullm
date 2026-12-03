"""Hello Doctor AI physician (AI Doctor Engine) behind ``clinical-adapter-v1``.

The AI Doctor Engine (``insightitsGit/hellodoctor``, folder ``ai-doctor-engine``) is the
deterministic clinical reasoning engine of Hello Doctor. Only that engine is used here, not
the Hello Doctor app. It runs in-process:

* ``CPU_LLM_AI_DOCTOR_PATH`` points at ``ai-doctor-engine/src`` (or the package is installed).
* The engine is a prototype on synthetic data: placeholder clinical content, not clinician-signed.
  Every run is ``execution_mode=synthetic`` and every result says so.
* Each CPU-LLM tenant maps to its own engine tenant (``cpullm:<tenant>``). Charts, runs and the
  engine's audit log are tenant-scoped inside the engine as well.
* The patient's message goes through the engine's own fixed-vocabulary reader. CPU-LLM never adds
  clinical logic: findings, red flags, missing evidence and questions all come from the engine.
"""

from __future__ import annotations

import hashlib
import importlib
import os
import sys
import threading
from datetime import datetime, timedelta
from typing import Any, Mapping

from cpu_llm.compound.assistants.healthcare import CLINICAL_CONTRACT, ClinicalEngineError

_LOCK = threading.Lock()
_WORLD: Any = None
_ENGINE: Any = None
_URGENT_ACTIONS = ("EMERGENCY_CLINICIAN_NOW", "URGENT_CLINICIAN_REVIEW")
MAX_MESSAGE_CHARS = 2000
MAX_RECORDS = 200


def _import():
    path = os.environ.get("CPU_LLM_AI_DOCTOR_PATH")
    if path and path not in sys.path and os.path.isdir(path):
        sys.path.insert(0, path)
    try:
        return importlib.import_module("ai_doctor_engine.synthetic"), importlib.import_module("ai_doctor_engine.engine")
    except ImportError as exc:
        raise ClinicalEngineError("AI Doctor Engine is not installed (set CPU_LLM_AI_DOCTOR_PATH to "
                                  "ai-doctor-engine/src)") from exc


def available() -> bool:
    try:
        _import()
        return True
    except ClinicalEngineError:
        return False


def _engine():
    """One published engine per process (publishing compiles and fixture-checks every pathway once)."""
    global _WORLD, _ENGINE
    with _LOCK:
        if _ENGINE is None:
            synthetic, _ = _import()
            world = synthetic.SyntheticWorld()
            world.publish()
            _WORLD, _ENGINE = world, world.engine()
        return _WORLD, _ENGINE


def _engine_tenant(tenant_id: str) -> str:
    return "cpullm:" + tenant_id


def _patient_ids(tenant_id: str, chart_key: str) -> tuple[str, str]:
    digest = hashlib.sha256(f"{tenant_id}\x00{chart_key}".encode()).hexdigest()[:16]
    return f"SYN-CPU-{digest}", f"SYN-CPU-E-{digest}"


def _chart_rows(world, records: Mapping[str, Any] | None, chart: str | None) -> dict[str, list[dict[str, Any]]]:
    """Synthetic chart rows by source. ``chart`` names an engine fixture; ``records`` add or replace rows."""
    synthetic, _ = _import()
    sources = {s["source_id"] for s in world.source_config["sources"]}
    if chart is not None:
        if chart not in world.fixtures["fixtures"] or chart.startswith("PROMPT-"):
            raise ValueError(f"unknown synthetic chart {chart!r}")
        rows = synthetic.fixture_records(world.fixtures, chart)
        out = {s: [dict(r, record_id=r["record_id"] + "-cpu") for r in rows.get(s, [])] for s in sources}
    else:
        out = {s: [] for s in sources}
    if records:
        if not isinstance(records, Mapping):
            raise ValueError("records must map a source id to a list of rows")
        evaluation = datetime.fromisoformat(world.eval_time)
        count = 0
        for source, rows in records.items():
            if source not in sources:
                raise ValueError(f"unknown source {source!r}; use one of {sorted(sources)}")
            if not isinstance(rows, list):
                raise ValueError(f"records[{source!r}] must be a list")
            replaced = {r.get("concept") for r in rows if isinstance(r, Mapping)}
            kept = [r for r in out[source] if r["concept"] not in replaced]
            for i, row in enumerate(rows):
                count += 1
                if count > MAX_RECORDS:
                    raise ValueError(f"at most {MAX_RECORDS} records")
                if not isinstance(row, Mapping) or not isinstance(row.get("concept"), str) or "value" not in row:
                    raise ValueError(f"records[{source!r}][{i}] needs a concept and a value")
                if isinstance(row["value"], (int, float)) and not isinstance(row["value"], bool) and not row.get("unit"):
                    raise ValueError(f"records[{source!r}][{i}] ({row['concept']}): a numeric value needs a unit")
                item = {k: row[k] for k in ("concept", "value", "unit", "reporter", "verification_status", "method",
                                            "posture") if k in row}
                hours = float(row.get("hours_ago", 1))
                stamp = (evaluation - timedelta(hours=hours)).isoformat()
                item.update(observed_at=row.get("observed_at", stamp), recorded_at=row.get("recorded_at", stamp),
                            record_id=f"cpu-{source}-{i}")
                kept.append(item)
            out[source] = kept
    return out


class AiDoctorEngineAdapter:
    """Runs one encounter on the AI Doctor Engine and returns its RunResult plus a clinician view."""

    engine_id = "hellodoctor-ai-doctor-engine"

    def __init__(self) -> None:
        _import()
        self.engine_version = "unknown"

    def run(self, *, tenant_id: str, patient_message: str | None = None, records: Mapping[str, Any] | None = None,
            chart: str | None = None, level: str | None = None) -> dict[str, Any]:
        if patient_message is not None:
            if not isinstance(patient_message, str):
                raise ValueError("patient_message must be text")
            patient_message = patient_message.strip()[:MAX_MESSAGE_CHARS] or None
        if patient_message is None and not records and chart is None:
            raise ValueError("send the patient's message, chart records or a synthetic chart id")
        world, engine = _engine()
        _, engine_module = _import()
        tenant = _engine_tenant(tenant_id)
        chart_key = repr((chart, sorted((records or {}).items(), key=lambda kv: kv[0]) if records else None))
        patient_id, encounter_id = _patient_ids(tenant_id, chart_key)
        rows = _chart_rows(world, records, chart)
        with _LOCK:
            for source, adapter in world.adapters.items():
                adapter.records[(tenant, patient_id)] = [dict(r, encounter_id=encounter_id) for r in rows.get(source, [])]
            world.directory.bindings.setdefault(tenant, {})[patient_id] = [encounter_id]
            sources = engine.cfg.sources
            sources.authorized.setdefault(tenant, [s["source_id"] for s in world.source_config["sources"]])
        principal = engine_module.Principal(tenant, "cpu-llm-assistant", "clinician", (patient_id,))
        body = dict(patient_id=patient_id, encounter_id=encounter_id, schema_version="1.0.0",
                    intended_use=world.deployment.intended_use(world.deployment.packs[0].pack_id),
                    execution_mode="synthetic")
        if patient_message:
            body["patient_message"] = patient_message
        try:
            result = engine.submit(principal, body)
            view = engine.view(tenant, result["run_id"], level)
        except Exception as exc:   # the engine fails closed; never invent a clinical answer
            raise ClinicalEngineError(f"AI Doctor Engine refused the run: {type(exc).__name__}") from exc
        self.engine_version = str(result.get("schema_version")) + "+" + str(world.engine_commit)
        return dict(result=result, view=view)


def to_receipt(run: Mapping[str, Any], *, audience: str, engine_version: str) -> dict[str, Any]:
    """Maps a RunResult onto the healthcare-assistant-v1 receipt (no clinical content is added)."""
    from cpu_llm.compound.schemas import digest
    result = run["result"]
    action = result.get("escalation_action")
    considerations = [dict(name=f["display"], code=f["finding_code"], rule_path=list(f.get("rule_ids") or []),
                           supporting=list(f.get("evidence_ids") or []), against=[], basis=f.get("basis", ""),
                           pathway=f.get("pathway_id"))
                      for f in result.get("candidate_findings_for_clinician_review") or []]
    red_flags = []
    if action:
        rules = sorted({r for e in result.get("safety_events") or [] for r in e.get("rule_ids") or []})
        red_flags.append(dict(flag=action.replace("_", " ").capitalize(), urgency="urgent" if action in _URGENT_ACTIONS
                              else "soon", rule=", ".join(rules), action=action))
    missing = [f"{m['code']}: {m.get('required_concept') or m.get('pathway_id') or ''}".strip()
               for m in result.get("missing_evidence") or []]
    approval = result.get("content_approval") or {}
    reading = result.get("message_reading") or {}
    return dict(
        schema="healthcare-assistant-v1", contract=CLINICAL_CONTRACT, engine_id=AiDoctorEngineAdapter.engine_id,
        engine_version=engine_version, audience=audience, engine_status=result["status"],
        run_id=result["run_id"], snapshot_ref=result.get("snapshot_ref"), audit_trace_ref=result.get("audit_trace_ref"),
        observations_digest=digest(dict(run_id=result["run_id"], snapshot=result.get("snapshot_ref"))),
        observations=len(result.get("cited_evidence") or []), missing_observations=[],
        considerations=considerations, red_flags=red_flags, urgent=bool(action in _URGENT_ACTIONS),
        missing_information=missing, questions=[q["text"] for q in result.get("proposed_questions") or []],
        selected_pathways=list(result.get("selected_pathways") or []),
        cited_evidence=list(result.get("cited_evidence") or []),
        message_reading=dict(items=[dict(concept=i["concept"], value=i["value"], text=i.get("text"),
                                         negated=i.get("negated", False)) for i in reading.get("items") or []],
                             meaning_hits=len(((reading.get("meaning") or {}).get("hits")) or [])) if reading else None,
        engine_view=(run.get("view") or {}).get("text"),
        content_signed=bool(approval.get("all_clinician_signed")),
        limitations=["Prototype on synthetic data: clinical content is placeholder and not clinician-signed.",
                     "Deterministic rules give reproducible output, not guaranteed clinical correctness.",
                     "Not a diagnosis, prescription or treatment order."],
        review_required="physician", claim_status="REVIEW_REQUIRED")


def render(receipt: Mapping[str, Any]) -> str:
    lines = []
    if receipt["urgent"]:
        lines.append("URGENT: a red flag was detected. Seek immediate assessment by a clinician or emergency "
                     "services; do not wait for this review.")
    if receipt["audience"] == "patient":
        lines.append("This summary is for discussion with your clinician. It is not a diagnosis or treatment advice.")
        if receipt["questions"]:
            lines.append("Your clinician will need: " + " ".join(receipt["questions"]))
        if receipt["considerations"]:
            lines.append(f"A clinician will review {len(receipt['considerations'])} finding(s) with you.")
    else:
        lines.append(receipt.get("engine_view") or f"AI Doctor Engine status: {receipt['engine_status']}.")
    lines.append(f"Engine {receipt['engine_id']} ({receipt['contract']}), run {receipt['run_id']}. "
                 "Prototype, synthetic data only; physician review is required before any use.")
    return "\n".join(lines)

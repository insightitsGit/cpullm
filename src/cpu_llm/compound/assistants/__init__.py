"""Domain assistants on the capability registry (Design 07).

``domain.finance`` is read-only and validated against its own exact-arithmetic
tests; requested actions only create payload-bound approval requests.
``domain.healthcare`` runs Hello Doctor's AI physician (the AI Doctor Engine) when
it is installed or ``CPU_LLM_AI_DOCTOR_PATH`` points at it, else an injected or
module-configured ``clinical-adapter-v1`` engine. It is an unvalidated prototype on
synthetic data: available in development and pilot, refused in production.
"""

from __future__ import annotations

import os
import time
from typing import Any

from cpu_llm.compound.domains import IntelligenceDomain as D
from cpu_llm.compound.engines.cpu_nodes import legacy_receipt
from cpu_llm.compound.oversight import OversightError, Principal
from cpu_llm.compound.policy import DataClass, Feature
from cpu_llm.compound.registry import Engine, RiskTier, ValidationStatus, manifest


def _records(task, ctx, key: str):
    from cpu_llm.compound.assistants.finance import extract_records
    data = task.typed_input.get(key)
    if data is not None:
        return data
    for text in (task.typed_input.get("query") or "", ctx.question):
        found = extract_records(text)
        if found is not None:
            return found
    return None


def _requester(ctx) -> Principal:
    return Principal(principal_id=ctx.caller_id or "appliance-caller", tenant_id=ctx.tenant_id,
                     roles=frozenset(ctx.roles))


class FinanceAssistant(Engine):
    manifest = manifest(
        "domain.finance", "1.0.0", D.FINANCIAL, ["finance"],
        "Read-only financial analysis: exact minor-unit arithmetic, balance verification, reconciliation, "
        "journal validation, cash flow and rule checks with a numerical trace. Actions need human approval.",
        input_schema="finance-records-v1", output_schema="finance-assistant-v1", required_evidence="supplied_fields",
        produces=["computed_verified", "insufficient_evidence"], feature=Feature.FINANCE_ASSISTANT,
        verification="exact_integer_minor_units", risk_tier=RiskTier.REVIEW_REQUIRED, priority=30,
        concurrency_safe=True, data_classes=[DataClass.CONFIDENTIAL],
        limitations=["Read-only; no payment, posting, filing or trade adapter exists",
                     "Records are taken as supplied; source-system extraction is not verified"])

    def run(self, ctx, task, run):
        from cpu_llm.compound.assistants.finance import FinanceRecordError, analyze, render
        started = time.perf_counter()
        records = _records(task, ctx, "records")
        if records is None:
            text = ("Send the records as a JSON object with an explicit currency, for example transactions, "
                    "opening_balance and closing_balance, bank_statement or journal_entries.")
            return legacy_receipt(task, self.manifest.version, dict(
                status="needs_clarification", answer_status="needs_clarification", reply=dict(text=text),
                answer_evidence=[]), ctx=ctx, started=started)
        try:
            receipt = analyze(records)
        except FinanceRecordError as exc:
            text = f"The finance check abstained: {exc}."
            return legacy_receipt(task, self.manifest.version, dict(
                status="insufficient_evidence", answer_status="insufficient_evidence", reply=dict(text=text),
                answer_evidence=[], finance_assistant=dict(error=str(exc), read_only=True)), ctx=ctx, started=started)
        text = render(receipt)
        status = "computed" if receipt["results"] and not receipt["missing"] else (
            "partial" if receipt["results"] else "insufficient_evidence")
        response = dict(status=status, answer_status=status, reply=dict(text=text), answer_evidence=[],
                        finance_assistant=receipt, review_status="findings_need_review" if receipt["findings"] else "none",
                        judgment=dict(outcome=status, complete=status == "computed"))
        action = receipt.get("requested_action")
        if action is not None:
            payload = dict(action=action, records_digest=receipt["records_digest"])
            try:
                item = run.services.approvals.request(
                    tenant_id=ctx.tenant_id, requested_by=_requester(ctx), action="finance.action", payload=payload,
                    summary=f"Proposed {action['kind']} (not executed)",
                    rationale="Requested in the finance request; supporting computation is in the trace.",
                    uncertainty="Records are as supplied; verify against the system of record.",
                    consequences="Approval does not execute anything in this release; no write adapter exists.",
                    evidence_snapshot=receipt["records_digest"], policy_version=ctx.policy_version)
                response["approval"] = item.public()
                response["review_status"] = "approval_required"
                response["reply"]["text"] += (f"\nRequested {action['kind']} was NOT executed. Approval request "
                                              f"{item.approval_id} needs {item.approvals_required} "
                                              f"{item.required_role} approval(s); this release has no write adapter.")
            except OversightError as exc:
                response["approval"] = dict(state="refused", reason=str(exc))
        return legacy_receipt(task, self.manifest.version, response, ctx=ctx, started=started)


class HealthcareAssistant(Engine):
    manifest = manifest(
        "domain.healthcare", "0.1.0", D.HEALTHCARE, ["healthcare"],
        "Hello Doctor AI physician (AI Doctor Engine): reads the patient's message and chart, returns candidate "
        "findings, missing evidence, questions or an escalation for clinician review. Not a diagnosis.",
        input_schema="clinical-observations-v1", output_schema="healthcare-assistant-v1",
        required_evidence="supplied_fields", produces=["unverified_hypothesis"], hypothesis=True,
        feature=Feature.HEALTHCARE_ASSISTANT, validation=ValidationStatus.UNVALIDATED,
        risk_tier=RiskTier.REVIEW_REQUIRED, data_classes=[DataClass.HEALTH], priority=30,
        limitations=["Prototype: AI Doctor Engine content is placeholder and synthetic-only",
                     "Not clinically validated; refused in production environments"])

    def __init__(self, services) -> None:
        self.services = services

    def _engine(self):
        from cpu_llm.compound.assistants.healthcare import HelloDoctorAdapter
        engine = getattr(self.services, "healthcare_engine", None)
        return engine if engine is not None else HelloDoctorAdapter()

    def _ai_doctor(self):
        if getattr(self.services, "healthcare_engine", None) is not None:
            return None
        from cpu_llm.compound.assistants import ai_doctor
        if os.environ.get("CPU_LLM_HELLODOCTOR_MODULE") or not ai_doctor.available():
            return None
        return ai_doctor.AiDoctorEngineAdapter()

    def health(self) -> str:
        from cpu_llm.compound.assistants import ai_doctor
        if getattr(self.services, "healthcare_engine", None) is not None or os.environ.get("CPU_LLM_HELLODOCTOR_MODULE") \
                or ai_doctor.available():
            return "ok"
        return "clinical engine not configured"

    def run(self, ctx, task, run):
        from cpu_llm.compound.assistants.healthcare import ClinicalEngineError, assess, render
        started = time.perf_counter()
        data = _records(task, ctx, "clinical")
        audience = str((data or {}).get("audience") or ctx.presentation.get("audience") or "clinician")
        adapter = self._ai_doctor()
        if adapter is not None:
            return self._run_ai_doctor(ctx, task, run, adapter, data, audience, started)
        observations = data.get("observations") if isinstance(data, dict) else None
        if not observations:
            text = ("Send observations as JSON: {\"observations\": [{\"name\", \"value\", \"unit\", \"timestamp\", "
                    "\"source\"}], \"audience\": \"clinician\" or \"patient\"}.")
            return legacy_receipt(task, self.manifest.version, dict(
                status="needs_clarification", answer_status="needs_clarification", reply=dict(text=text),
                answer_evidence=[]), ctx=ctx, started=started)
        try:
            receipt = assess(observations, self._engine(), audience=audience)
        except (ValueError, ClinicalEngineError) as exc:
            return legacy_receipt(task, self.manifest.version, dict(
                status="unsupported", answer_status="unsupported", reply=dict(text=f"Clinical assessment unavailable: {exc}."),
                answer_evidence=[]), ctx=ctx, started=started)
        return self._respond(ctx, task, run, receipt, render(receipt), started)

    def _run_ai_doctor(self, ctx, task, run, adapter, data, audience, started):
        from cpu_llm.compound.assistants import ai_doctor
        from cpu_llm.compound.assistants.healthcare import AUDIENCES, ClinicalEngineError
        data = data if isinstance(data, dict) else {}
        message = data.get("patient_message")
        if message is None and not data:
            message = task.typed_input.get("query") or ctx.question
        if audience not in AUDIENCES:
            audience = "clinician"
        try:
            outcome = adapter.run(tenant_id=ctx.tenant_id, patient_message=message, records=data.get("records"),
                                  chart=data.get("chart"), level=data.get("level"))
        except (ValueError, ClinicalEngineError) as exc:
            return legacy_receipt(task, self.manifest.version, dict(
                status="unsupported", answer_status="unsupported", answer_evidence=[],
                reply=dict(text=f"Clinical assessment unavailable: {exc}.")), ctx=ctx, started=started)
        receipt = ai_doctor.to_receipt(outcome, audience=audience, engine_version=adapter.engine_version)
        return self._respond(ctx, task, run, receipt, ai_doctor.render(receipt), started)

    def _respond(self, ctx, task, run, receipt, text, started):
        priority = "urgent" if receipt["urgent"] else "routine"
        item = run.services.approvals.request(
            tenant_id=ctx.tenant_id, requested_by=_requester(ctx), action="healthcare.review",
            payload=dict(observations_digest=receipt["observations_digest"], engine=receipt["engine_version"],
                         considerations=[c["name"] for c in receipt["considerations"]]),
            summary="Physician review of the clinical engine's output",
            rationale="Deterministic rule paths are listed with each consideration.",
            uncertainty="; ".join(receipt["missing_information"][:5]) or "none recorded",
            consequences="Unreviewed output must not guide care.", evidence_snapshot=receipt["observations_digest"],
            policy_version=ctx.policy_version, risk_tier=RiskTier.REVIEW_REQUIRED, priority=priority)
        receipt["review"] = item.public()
        response = dict(status="hypotheses", answer_status="hypotheses", reply=dict(text=text),
                        answer_evidence=[], healthcare_assistant=receipt, review_status=item.state.value,
                        judgment=dict(outcome="hypotheses", complete=True))
        return legacy_receipt(task, self.manifest.version, response, ctx=ctx, started=started)


def register_assistants(services) -> None:
    for engine in (FinanceAssistant(), HealthcareAssistant(services)):
        if not services.registry.has(engine.manifest.capability_id):
            services.registry.register(engine)

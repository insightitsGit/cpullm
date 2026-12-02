"""Hello Doctor AI physician (AI Doctor Engine) through the healthcare assistant.

Needs the engine source: CPU_LLM_AI_DOCTOR_PATH=<hellodoctor>/ai-doctor-engine/src (skipped otherwise).
The engine's own content is placeholder and synthetic-only; these tests check the integration contract,
not clinical correctness.
"""
import json
import os
from types import SimpleNamespace

import pytest

from cpu_llm.compound.assistants import ai_doctor
from cpu_llm.compound.orchestrator import run_orchestrated
from cpu_llm.compound.policy import TenantPolicy
from cpu_llm.compound.services import CompoundServices

pytestmark = pytest.mark.skipif(not os.environ.get('CPU_LLM_AI_DOCTOR_PATH') or not ai_doctor.available(),
                                reason='AI Doctor Engine not available (set CPU_LLM_AI_DOCTOR_PATH)')


class Guard:
    def check(self, text):
        return SimpleNamespace(decision='allow')


def appliance(tenant='clinic-a', policy=None):
    services = CompoundServices.create()
    if policy is not None:
        services.policies.put(policy)
    return SimpleNamespace(tenant_id=tenant, guard=Guard(), _compound=services, strict_evidence=False)


def ask(app, message, **options):
    return run_orchestrated(app, message, dict(mode='adaptive', **options))


def test_patient_message_is_read_by_the_engine_and_missing_evidence_becomes_questions():
    result = ask(appliance(), "I've been dizzy since this morning when I stand up.")
    receipt = result['healthcare_assistant']
    assert result['answer_status'] == 'hypotheses'
    assert receipt['engine_id'] == 'hellodoctor-ai-doctor-engine' and receipt['engine_status'] == 'awaiting_evidence'
    assert receipt['questions'] and receipt['considerations'] == []
    assert any(i['concept'] == 'HD:chief-complaint' for i in receipt['message_reading']['items'])
    assert 'not a diagnosis' in result['reply']['text'].lower()
    assert receipt['review']['state'] == 'pending' and receipt['review']['required_role'] == 'physician'


def test_engine_red_flag_escalates_immediately():
    result = ask(appliance(), 'My speech is slurred and I feel dizzy.')
    receipt = result['healthcare_assistant']
    assert receipt['engine_status'] == 'escalated' and receipt['urgent']
    assert result['reply']['text'].startswith('URGENT')
    assert receipt['review']['state'] == 'escalated' and receipt['review']['priority'] == 'urgent'


def test_synthetic_chart_returns_cited_findings_for_clinician_review():
    result = ask(appliance(), 'Patient chart for review: ' + json.dumps({'chart': 'FX-DIZ-ORTHOSTATIC'}))
    receipt = result['healthcare_assistant']
    assert receipt['engine_status'] == 'completed_for_review'
    finding = receipt['considerations'][0]
    assert finding['code'] == 'F-DIZ-ORTHOSTATIC' and finding['rule_path'] and finding['supporting']
    assert receipt['cited_evidence'] and not receipt['content_signed']


def test_patient_audience_and_supplied_records():
    payload = {'patient_message': 'I feel dizzy', 'audience': 'patient', 'records': {
        'ehr-demographics': [{'concept': 'LOINC:30525-0', 'value': 70, 'unit': 'a', 'hours_ago': 100}]}}
    result = ask(appliance(), 'Patient report: ' + json.dumps(payload))
    text = result['reply']['text']
    assert text.startswith('This summary is for discussion with your clinician')
    assert 'Candidate finding' not in text
    bad = dict(payload, records={'ehr-demographics': [{'concept': 'LOINC:30525-0', 'value': 70}]})
    result = ask(appliance(), 'Patient report: ' + json.dumps(bad))
    assert result['answer_status'] == 'unsupported' and 'needs a unit' in result['reply']['text']


def test_tenants_get_separate_engine_tenants_and_production_is_refused():
    a = ask(appliance('clinic-a'), 'My speech is slurred and I feel dizzy.')['healthcare_assistant']
    b = ask(appliance('clinic-b'), 'My speech is slurred and I feel dizzy.')['healthcare_assistant']
    assert a['run_id'] != b['run_id']
    assert a['audit_trace_ref'].startswith('audit:cpullm:clinic-a:')
    assert b['audit_trace_ref'].startswith('audit:cpullm:clinic-b:')
    production = appliance(policy=TenantPolicy(tenant_id='clinic-a', environment='production'))
    result = ask(production, 'My speech is slurred and I feel dizzy.')
    assert result['orchestration']['plan']['tasks'] == []
    assert 'unvalidated' in result['orchestration']['plan']['gaps'][0]['reason']


def test_strict_mode_never_reaches_the_engine():
    result = run_orchestrated(appliance(), 'My speech is slurred and I feel dizzy.', {'mode': 'adaptive'}, strict=True)
    assert 'healthcare_assistant' not in result

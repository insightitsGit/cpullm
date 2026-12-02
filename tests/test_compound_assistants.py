"""Phase 7 (Design 07): finance and healthcare assistants and human-in-the-loop review."""
import json
from types import SimpleNamespace

import pytest

from cpu_llm.compound.assistants.finance import FinanceRecordError, analyze, extract_records
from cpu_llm.compound.assistants.healthcare import (ClinicalEngineError, FictionalReferenceEngine, HelloDoctorAdapter,
                                                    assess, validate_engine_output)
from cpu_llm.compound.oversight import ApprovalState, OversightError, Principal
from cpu_llm.compound.orchestrator import run_orchestrated
from cpu_llm.compound.policy import Feature, FeatureFlags, TenantPolicy
from cpu_llm.compound.services import CompoundServices

BASE = dict(currency='USD', rounding='ROUND_HALF_EVEN', opening_balance='1000.00', closing_balance='1225.50',
            transactions=[dict(id='t1', date='2026-01-03', amount='250.00', category='sales'),
                          dict(id='t2', date='2026-01-05', amount='-24.50', category='fees'),
                          dict(id='t3', date='2026-01-09', amount='0.10', category='interest'),
                          dict(id='t4', date='2026-01-09', amount='0.20', category='interest'),
                          dict(id='t5', date='2026-01-10', amount='-0.30', category='fees')])


def records(**changes):
    data = json.loads(json.dumps(BASE))
    data.update(changes)
    return data


# -- exact arithmetic --------------------------------------------------------------------------------
def test_balance_verification_is_exact_where_binary_floats_are_not():
    assert 0.1 + 0.2 - 0.3 != 0                       # the float trap this assistant must avoid
    receipt = analyze(records())
    balance = receipt['results']['balance']
    assert balance == dict(opening='1000.00', movement='225.50', expected='1225.50', stated='1225.50',
                           difference='0.00', verified=True, steps=balance['steps'])
    flow = receipt['results']['cash_flow']
    assert (flow['inflow'], flow['outflow'], flow['net']) == ('250.30', '-24.80', '225.50')
    assert flow['by_category'] == {'fees': '-24.80', 'interest': '0.30', 'sales': '250.00'}
    assert all(step['step_id'] and step['operation'] for step in receipt['trace'])


def test_balance_difference_is_reported_not_hidden():
    receipt = analyze(records(closing_balance='1225.49'))
    assert receipt['results']['balance']['difference'] == '-0.01' and not receipt['results']['balance']['verified']
    assert receipt['findings'][0]['check'] == 'balance'


@pytest.mark.parametrize('change, message', [
    (dict(transactions=[dict(id='t1', date='2026-01-03', amount=0.1)]), 'binary floats'),
    (dict(transactions=[dict(id='t1', date='2026-01-03', amount='10.001')]), 'more precision'),
    (dict(transactions=[dict(id='t1', date='2026-01-03', amount='5.00', currency='EUR')]), 'without an explicit'),
    (dict(currency='usd dollars'), 'ISO 4217'),
    (dict(transactions=[dict(id='t1', date='2026-01-03', amount='1'), dict(id='t1', date='2026-01-04', amount='2')]),
     'duplicate id'),
    (dict(transactions=[dict(date='2026-01-03', amount='1')]), 'needs an id'),
    (dict(transactions=[dict(id='t1', date='03/01/2026', amount='1')]), 'ISO'),
    (dict(rounding='BANKERS'), 'rounding'),
    (dict(exchange_rates=[dict(**{'from': 'EUR', 'to': 'USD', 'rate': '1.08'})]), 'source and as_of'),
])
def test_unsafe_or_incomplete_records_abstain(change, message):
    with pytest.raises(FinanceRecordError, match=message):
        analyze(records(**change))


def test_float_amounts_inside_json_text_are_refused():
    message = 'Reconcile: {"currency": "USD", "transactions": [{"id": "a", "date": "2026-01-01", "amount": 10.5}]}'
    with pytest.raises(FinanceRecordError, match='binary floats'):
        analyze(extract_records(message))


def test_conversion_uses_an_explicit_sourced_rate_and_rounding_policy():
    rate = dict(**{'from': 'EUR', 'to': 'USD', 'rate': '1.0850', 'source': 'ECB', 'as_of': '2026-01-31'})
    data = dict(currency='USD', rounding='ROUND_HALF_EVEN', exchange_rates=[rate],
                transactions=[dict(id='e1', date='2026-01-03', amount='10.05', currency='EUR')])
    receipt = analyze(data)
    assert receipt['results']['cash_flow']['net'] == '10.90'          # 10.904250 -> 10.90 (half even)
    step = next(s for s in receipt['trace'] if s['operation'] == 'fx_convert')
    assert step['rate_source'] == 'ECB' and step['rounding'] == 'ROUND_HALF_EVEN'
    jpy = analyze(dict(currency='JPY', transactions=[dict(id='j', date='2026-01-01', amount='1500')]))
    assert jpy['minor_units'] == 0 and jpy['results']['cash_flow']['net'] == '1500'


def test_reconciliation_matches_by_id_then_unique_amount_and_date_window():
    data = records(bank_statement=[dict(id='t1', date='2026-01-03', amount='250.00'),
                                   dict(id='b9', date='2026-01-06', amount='-24.50'),
                                   dict(id='b10', date='2026-01-20', amount='99.00')])
    rec = analyze(data)['results']['reconciliation']
    assert {(m['ledger_id'], m['bank_id'], m['rule']) for m in rec['matched']} == {
        ('t1', 't1', 'id_and_amount'), ('t2', 'b9', 'amount_and_date_window')}
    assert {u['id'] for u in rec['unmatched_ledger']} == {'t3', 't4', 't5'}
    assert rec['unmatched_bank'] == [dict(id='b10', amount='99.00')] and not rec['reconciled']


def test_journal_entries_must_balance_and_accounts_are_totalled():
    entries = [dict(id='j1', lines=[dict(account='cash', debit='250.00'), dict(account='revenue', credit='250.00')]),
               dict(id='j2', lines=[dict(account='fees', debit='24.50'), dict(account='cash', credit='24.00')])]
    journal = analyze(dict(currency='USD', journal_entries=entries))['results']['journal']
    assert journal['unbalanced'] == [dict(id='j2', debit='24.50', credit='24.00', difference='0.50')]
    assert journal['account_balances'] == {'cash': '226.00', 'fees': '24.50', 'revenue': '-250.00'}
    with pytest.raises(FinanceRecordError, match='exactly one'):
        analyze(dict(currency='USD', journal_entries=[dict(id='j', lines=[dict(account='x', debit='1', credit='1')])]))


def test_rules_are_enforced_with_versions():
    data = records(rules=[dict(kind='max_transaction', amount='100.00', version='2026.1'),
                          dict(kind='allowed_categories', categories=['sales', 'fees'])])
    rules = analyze(data)['results']['rules']
    assert rules[0] == dict(rule='max_transaction', passed=False, violations=['t1'], rule_version='2026.1')
    assert rules[1]['violations'] == ['t3', 't4']
    with pytest.raises(FinanceRecordError, match='unknown rule'):
        analyze(records(rules=[dict(kind='vibes')]))


# -- orchestration and approvals -----------------------------------------------------------------------
class Guard:
    def check(self, text):
        return SimpleNamespace(decision='allow')


def appliance(flags=None, engine=None, policy=None):
    services = CompoundServices.create(flags=flags)
    services.healthcare_engine = engine
    if policy is not None:
        services.policies.put(policy)
    return SimpleNamespace(tenant_id='t1', guard=Guard(), _compound=services, strict_evidence=False), services


def test_finance_assistant_renders_only_computed_numbers_through_orchestration():
    app, _ = appliance()
    message = 'Reconcile these ledger transactions: ' + json.dumps(records())
    result = run_orchestrated(app, message, {'mode': 'adaptive'})
    assert result['orchestration']['plan']['tasks'][0]['capability'] == 'domain.finance'
    assert result['answer_status'] == 'computed'
    assert 'difference USD 0.00 (verified)' in result['reply']['text']
    assert result['finance_assistant']['read_only'] is True


def test_finance_action_creates_a_bound_approval_and_never_executes():
    app, services = appliance()
    data = records(action=dict(kind='post_adjustment', amount='-0.01', account='suspense'))
    result = run_orchestrated(app, 'Reconcile the ledger: ' + json.dumps(data), {'mode': 'adaptive'})
    approval = result['approval']
    assert approval['state'] == 'pending' and approval['approvals_required'] == 2
    assert 'NOT executed' in result['reply']['text']
    approvals = services.approvals
    payload = dict(action=data['action'], records_digest=result['finance_assistant']['records_digest'])
    requester = Principal('appliance-caller', 't1', frozenset({'finance_approver'}))
    a1, a2 = (Principal(n, 't1', frozenset({'finance_approver'})) for n in ('ann', 'bob'))
    with pytest.raises(OversightError):                 # separation of duties
        approvals.approve('t1', approval['approval_id'], requester, payload=payload)
    with pytest.raises(OversightError):                 # model principals never approve
        approvals.approve('t1', approval['approval_id'], Principal('model:gpt', 't1', frozenset({'finance_approver'}),
                                                                   kind='model'), payload=payload)
    with pytest.raises(OversightError):                 # payload changed after review
        approvals.approve('t1', approval['approval_id'], a1, payload=dict(payload, action=dict(kind='payment')))
    approvals.approve('t1', approval['approval_id'], a1, payload=payload)
    assert approvals.get('t1', approval['approval_id']).state is ApprovalState.PENDING   # needs two
    approvals.approve('t1', approval['approval_id'], a2, payload=payload)
    executor = Principal('svc-runner', 't1', frozenset({'finance_approver'}))
    approvals.authorize_execution('t1', approval['approval_id'], executor=executor, payload=payload, policy_version='1')
    with pytest.raises(OversightError):                 # consumed exactly once
        approvals.authorize_execution('t1', approval['approval_id'], executor=executor, payload=payload, policy_version='1')
    with pytest.raises(OversightError):                 # other tenants cannot see it
        approvals.get('t2', approval['approval_id'])


def test_finance_request_without_records_asks_for_them():
    app, _ = appliance()
    result = run_orchestrated(app, 'Reconcile my bank statement please.', {'mode': 'adaptive'})
    assert result['answer_status'] == 'needs_clarification'


def test_finance_is_refused_in_strict_mode_and_when_disabled():
    app, _ = appliance()
    strict = run_orchestrated(app, 'Reconcile the ledger: ' + json.dumps(records()), {'mode': 'adaptive'}, strict=True)
    assert strict['orchestration']['plan']['tasks'] == []
    app, _ = appliance(flags=FeatureFlags().with_overrides({Feature.FINANCE_ASSISTANT.value: False}))
    off = run_orchestrated(app, 'Reconcile the ledger: ' + json.dumps(records()), {'mode': 'adaptive'})
    assert all(t['capability'] != 'domain.finance' for t in off['orchestration']['plan']['tasks'])


# -- healthcare --------------------------------------------------------------------------------------
OBS = [dict(name='sign_alpha', value='present', timestamp='2026-12-01T10:00Z', source='intake'),
       dict(name='temperature', value='38.2', unit='C', timestamp='2026-12-01T10:00Z', source='device')]


def test_healthcare_contract_validates_observations_and_engine_output():
    with pytest.raises(ValueError, match='needs a unit'):
        assess([dict(name='temperature', value='38.2')], FictionalReferenceEngine())
    with pytest.raises(ClinicalEngineError):
        validate_engine_output(dict(considerations='Condition X'))
    with pytest.raises(ClinicalEngineError):
        validate_engine_output(dict(red_flags=[dict(flag='x', urgency='whenever')]))
    receipt = assess(OBS, FictionalReferenceEngine())
    assert [c['name'] for c in receipt['considerations']] == ['Fictional condition A']
    assert receipt['review_required'] == 'physician' and 'Not a diagnosis' in receipt['limitations'][-1]
    assert assess(OBS, FictionalReferenceEngine())['observations_digest'] == receipt['observations_digest']


def test_hello_doctor_adapter_fails_closed_when_not_configured(monkeypatch):
    monkeypatch.delenv('CPU_LLM_HELLODOCTOR_MODULE', raising=False)
    with pytest.raises(ClinicalEngineError, match='not configured'):
        HelloDoctorAdapter()
    with pytest.raises(ClinicalEngineError, match='could not be loaded'):
        HelloDoctorAdapter('no_such_module_xyz:engine')


def test_healthcare_is_refused_without_an_engine_or_when_switched_off(monkeypatch):
    from cpu_llm.compound.assistants import ai_doctor
    monkeypatch.delenv('CPU_LLM_HELLODOCTOR_MODULE', raising=False)
    monkeypatch.setattr(ai_doctor, 'available', lambda: False)
    message = 'Patient observations for clinician review: ' + json.dumps(dict(observations=OBS))
    app, _ = appliance()
    result = run_orchestrated(app, message, {'mode': 'adaptive'})
    assert result['orchestration']['plan']['tasks'] == []
    assert result['orchestration']['plan']['gaps'][0]['intent'] == 'healthcare'
    flags = FeatureFlags().with_overrides({Feature.HEALTHCARE_ASSISTANT.value: False})
    app, _ = appliance(flags=flags, engine=FictionalReferenceEngine())
    assert run_orchestrated(app, message, {'mode': 'adaptive'})['orchestration']['plan']['tasks'] == []


@pytest.mark.parametrize('message', ["I've been dizzy since this morning when I stand up.", 'My chest hurts.',
                                     'I have pain in my lower back', 'My head is pounding and I threw up'])
def test_patient_style_messages_route_to_healthcare(message):
    from cpu_llm.compound.intent import _classify_one
    assert _classify_one(message)[0] == 'healthcare'


@pytest.mark.parametrize('message', ['What is the Aster?', 'My code hurts my brain?',
                                     'I am tired of reconciling this ledger', 'What limits telescope sensitivity?'])
def test_ordinary_messages_do_not_route_to_healthcare(message):
    from cpu_llm.compound.intent import _classify_one
    assert _classify_one(message)[0] != 'healthcare'


def enabled_health(engine=None):
    flags = FeatureFlags().with_overrides({Feature.HEALTHCARE_ASSISTANT.value: True})
    policy = TenantPolicy(tenant_id='t1', enabled_capabilities=frozenset({'domain.healthcare'}))
    return appliance(flags=flags, engine=engine or FictionalReferenceEngine(), policy=policy)


def test_enabled_healthcare_returns_considerations_for_physician_review():
    app, services = enabled_health()
    message = 'Patient observations for clinician review: ' + json.dumps(dict(observations=OBS))
    result = run_orchestrated(app, message, {'mode': 'adaptive'})
    assert result['answer_status'] == 'hypotheses'
    text = result['reply']['text']
    assert 'for clinician review (not a diagnosis)' in text and 'Fictional condition A' in text
    review = result['healthcare_assistant']['review']
    assert review['state'] == 'pending' and review['required_role'] == 'physician'


def test_urgent_red_flags_are_surfaced_first_and_escalated_without_waiting():
    app, services = enabled_health()
    obs = OBS + [dict(name='sign_omega', value='present', timestamp='2026-12-01T10:05Z', source='intake')]
    result = run_orchestrated(app, 'Patient observations: ' + json.dumps(dict(observations=obs)), {'mode': 'adaptive'})
    assert result['reply']['text'].startswith('URGENT')
    assert result['healthcare_assistant']['review']['state'] == 'escalated'
    assert result['healthcare_assistant']['review']['priority'] == 'urgent'


def test_patient_audience_gets_a_separate_presentation():
    app, _ = enabled_health()
    message = 'Patient symptoms: ' + json.dumps(dict(observations=OBS, audience='patient'))
    text = run_orchestrated(app, message, {'mode': 'adaptive'})['reply']['text']
    assert 'not a diagnosis or treatment advice' in text and 'Fictional condition A' not in text


def test_unvalidated_healthcare_never_receives_production_requests():
    flags = FeatureFlags().with_overrides({Feature.HEALTHCARE_ASSISTANT.value: True})
    policy = TenantPolicy(tenant_id='t1', enabled_capabilities=frozenset({'domain.healthcare'}),
                          environment='production')
    app, _ = appliance(flags=flags, engine=FictionalReferenceEngine(), policy=policy)
    result = run_orchestrated(app, 'Patient symptoms: ' + json.dumps(dict(observations=OBS)), {'mode': 'adaptive'})
    assert result['orchestration']['plan']['tasks'] == []
    assert 'unvalidated' in result['orchestration']['plan']['gaps'][0]['reason']

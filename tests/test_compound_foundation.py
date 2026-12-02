"""Phase 1 (Design 06): versioned contracts, registry, policy, budgets, input protocol, oversight."""
import threading

import pytest

from cpu_llm.compound.audit import AuditLog, Redactor
from cpu_llm.compound.budget import BudgetExceeded, CancellationToken, ExecutionBudget, resolve_limits
from cpu_llm.compound.context import RequestContext
from cpu_llm.compound.domains import DOMAIN_STATUS, DomainStatus, IntelligenceDomain
from cpu_llm.compound.input_protocol import (InterpretationRequest, ValidationFailure, INPUT_SCHEMA,
                                             validate_interpretation)
from cpu_llm.compound.oversight import (ApprovalService, ApprovalState, OversightError, Principal)
from cpu_llm.compound.policy import (DataClass, DisclosurePolicy, Feature, FeatureFlags, PolicyStore,
                                     TenantPolicy)
from cpu_llm.compound.registry import (CapabilityRegistry, FunctionEngine, RegistryError, RiskTier,
                                       ValidationStatus, manifest)
from cpu_llm.compound.schemas import (Claim, EpistemicStatus, EvidenceRef, Provenance, TaskEnvelope,
                                      UnknownStatus, canonical_json, epistemic_from_legacy)


def _engine(cid, **values):
    return FunctionEngine(manifest(cid, '1.0', IntelligenceDomain.DETERMINISTIC, ['factual'], 'test', **values),
                          lambda ctx, task, services: None)


def test_legacy_statuses_map_explicitly_and_unknown_values_are_rejected():
    assert epistemic_from_legacy('answered') is EpistemicStatus.SUPPORTED
    assert epistemic_from_legacy('computed') is EpistemicStatus.COMPUTED_VERIFIED
    assert epistemic_from_legacy('hypotheses') is EpistemicStatus.UNVERIFIED_HYPOTHESIS
    assert epistemic_from_legacy('blocked') is None
    with pytest.raises(UnknownStatus):
        epistemic_from_legacy('probably_true')


def test_claims_and_evidence_have_stable_ids_and_supported_claims_need_evidence():
    prov = Provenance(origin='core.answer', origin_version='1', task_id='t1')
    ev = EvidenceRef(document_id='doc-p0001', quote='The Aster is blue.', start=0, end=18)
    assert ev.evidence_id == EvidenceRef(document_id='doc-p0001', quote='The Aster is blue.', start=0, end=18).evidence_id
    claim = Claim(text='The Aster is blue.', status=EpistemicStatus.SUPPORTED, provenance=prov, evidence=(ev,))
    assert claim.claim_id == Claim(text='the aster is blue', status='supported', provenance=prov,
                                   evidence=(ev,)).claim_id
    with pytest.raises(ValueError):
        Claim(text='x', status=EpistemicStatus.SUPPORTED, provenance=prov)
    features = Claim.surface_features('It may not exceed 12.5 % per year')
    assert features['polarity'] == 'negative' and features['modality'] == 'hedged' and '12.5%' in features['quantities']
    verified = claim.with_status(EpistemicStatus.CONTRADICTED)
    assert verified.claim_id == claim.claim_id and claim.claim_id in verified.provenance.parent_ids


def test_task_envelopes_refuse_credentials_and_fingerprint_identical_work():
    with pytest.raises(ValueError):
        TaskEnvelope(task_id='t', capability_id='x.y', goal='g', typed_input={'api_key': 'sk-123'})
    a = TaskEnvelope(task_id='t1', capability_id='core.answer', goal='g', typed_input={'query': 'q'})
    b = TaskEnvelope(task_id='t2', capability_id='core.answer', goal='other', typed_input={'query': 'q'})
    assert a.fingerprint == b.fingerprint
    with pytest.raises(ValueError):
        canonical_json({'x': float('nan')})


def test_registry_versions_manifests_and_rejects_duplicates():
    registry = CapabilityRegistry()
    registry.register(_engine('core.alpha'))
    with pytest.raises(RegistryError):
        registry.register(_engine('core.alpha'))
    with pytest.raises(RegistryError):
        registry.register(FunctionEngine(manifest('core.alpha', '1.0', IntelligenceDomain.SYMBOLIC, ['factual'],
                                                  'changed'), lambda *a: None), replace=True)
    registry.register(FunctionEngine(manifest('core.alpha', '1.1', IntelligenceDomain.SYMBOLIC, ['factual'], 'changed'),
                                     lambda *a: None), replace=True)
    assert registry.versions() == {'core.alpha': '1.1'}
    with pytest.raises(ValueError):
        manifest('ext.bad', '1', IntelligenceDomain.GENERATIVE, ['x'], 'd', external=True, strict_compatible=True)


def test_policy_is_a_hard_filter_before_capability_match():
    registry = CapabilityRegistry()
    registry.register(_engine('core.safe', strict_compatible=True))
    registry.register(_engine('gen.llm', external=True, generative=True, feature=Feature.EXTERNAL_INTELLIGENCE))
    registry.register(_engine('health.cdss', default_enabled=False, validation=ValidationStatus.UNVALIDATED))
    registry.register(_engine('fin.approve', permissions=['finance_reviewer'], risk_tier=RiskTier.REVIEW_REQUIRED))
    policy = TenantPolicy(tenant_id='t1')
    flags = FeatureFlags()
    decide = lambda cid, **kw: registry.authorize(registry.get(cid).manifest, policy=kw.pop('policy', policy),
                                                  flags=kw.pop('flags', flags), strict=kw.pop('strict', False), **kw)
    assert decide('core.safe', strict=True)
    assert not decide('gen.llm')                       # feature off by default
    on = flags.with_overrides({'external_intelligence': True})
    assert not decide('gen.llm', flags=on)             # tenant disclosure still denies
    allowed = TenantPolicy(tenant_id='t1', disclosure=DisclosurePolicy(allow_external=True))
    assert decide('gen.llm', flags=on, policy=allowed)
    assert not decide('gen.llm', flags=on, policy=allowed, strict=True)
    assert not decide('health.cdss')                   # needs explicit enablement
    prod = TenantPolicy(tenant_id='t1', enabled_capabilities=frozenset({'health.cdss'}), environment='production')
    assert not decide('health.cdss', policy=prod)      # unvalidated never serves production
    assert not decide('fin.approve')
    assert decide('fin.approve', caller_roles={'finance_reviewer'})


def test_disclosure_is_deny_by_default_and_never_releases_credentials():
    default = DisclosurePolicy()
    assert not default.permits('openai-main', [DataClass.PUBLIC])[0]
    policy = DisclosurePolicy(allow_external=True, allowed_providers=frozenset({'openai-main'}),
                              allowed_data_classes=frozenset({DataClass.PUBLIC, DataClass.CREDENTIAL}))
    assert policy.permits('openai-main', [DataClass.PUBLIC])[0]
    assert not policy.permits('other', [DataClass.PUBLIC])[0]
    assert not policy.permits('openai-main', [DataClass.HEALTH])[0]
    assert not policy.permits('openai-main', [DataClass.CREDENTIAL])[0]


def test_feature_flags_from_environment_and_tenant_policies_are_isolated():
    flags = FeatureFlags.from_env({'CPU_LLM_FEATURES': 'external_intelligence,-adaptive_bridge'})
    assert flags.enabled('external_intelligence') and not flags.enabled(Feature.ADAPTIVE_BRIDGE)
    store = PolicyStore([TenantPolicy(tenant_id='a', disclosure=DisclosurePolicy(allow_external=True))])
    assert store.get('a').disclosure.allow_external
    assert not store.get('b').disclosure.allow_external


def test_budgets_are_atomic_bounded_by_operator_ceilings_and_cancel_at_deadline():
    limits = resolve_limits('adaptive', {'max_node_calls': 1000}, ceilings={'max_node_calls': 5})
    assert limits['max_node_calls'] == 5
    with pytest.raises(ValueError):
        resolve_limits('adaptive', {'max_rockets': 1})
    with pytest.raises(ValueError):
        resolve_limits('adaptive', {'max_rounds': -1})
    budget = ExecutionBudget(dict(limits, max_node_calls=100))
    threads = [threading.Thread(target=lambda: [budget.charge('node_calls') for _ in range(10)]) for _ in range(10)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert budget.used['node_calls'] == 100
    with pytest.raises(BudgetExceeded):
        budget.charge('node_calls')
    now = [0.0]
    token = CancellationToken(deadline=5.0, clock=lambda: now[0])
    child = token.child(1.0)
    assert not child.cancelled
    now[0] = 2.0
    assert child.cancelled and not token.cancelled   # a branch deadline never cancels the run
    sibling = token.child(None)
    token.cancel('user')
    assert sibling.cancelled and sibling.reason == 'user'


def test_request_context_is_immutable_and_partitions_caches_by_scope():
    class Caller:
        allowed_sources = frozenset({'a-p'})
        caller_id = 'u1'
        request_id = 'r1'
        role = 'reader'
    ctx = RequestContext.create(tenant_id='t', question='Q?', caller_context=Caller())
    other = RequestContext.create(tenant_id='t', question='Q?')
    assert ctx.scope_key != other.scope_key and ctx.request_id == 'r1' and 'reader' in ctx.roles
    with pytest.raises(Exception):
        ctx.tenant_id = 'x'


def _response(**overrides):
    base = dict(schema_version=INPUT_SCHEMA, request_id='r1', normalized_input='What is the price of Aster in 2024, not 2023?',
                correction_spans=[], intents=['factual'], objectives=[], entities=[{'text': 'Aster'}],
                relationships=[], subquestions=[], constraints=['not 2023'], assumptions=[], ambiguities=[],
                missing_information=[], suggested_domains=['deterministic'], rationale='r', confidence=0.7)
    base.update(overrides)
    return base


def test_input_protocol_rejects_unsafe_transformations():
    request = InterpretationRequest(request_id='r1', original_input='What is the prise of Aster in 2024, not 2023?',
                                    allowed_capabilities=())
    good = validate_interpretation(request, _response(correction_spans=[
        dict(start=12, end=17, original='prise', replacement='price')]), source='external:x')
    assert good.intents == ('factual',) and good.model_confidence == 0.7 and not good.needs_clarification
    bad_cases = [
        _response(request_id='other'),
        _response(normalized_input='What is the price of Aster in 2025, not 2023?'),
        _response(normalized_input='What is the price of Aster in 2024 and 2023?'),
        _response(intents=['launch_missiles']),
        _response(entities=[{'text': 'Borealis'}]),
        _response(correction_spans=[dict(start=0, end=4, original='Nope', replacement='What')]),
        _response(confidence=3),
        _response(extra='field'),
        _response(constraints=['budget under 900']),
    ]
    for case in bad_cases:
        with pytest.raises(ValidationFailure):
            validate_interpretation(request, case, source='external:x')
    assert validate_interpretation(request, _response(ambiguities=['which Aster?']), source='x').needs_clarification


def test_audit_log_is_hash_chained_and_redacts_secrets(tmp_path):
    redactor = Redactor()
    redactor.register('my-very-secret-value')
    log = AuditLog(tmp_path / 'audit.jsonl', redactor=redactor)
    log.append('credential.created', tenant_id='t', actor='u', note='key my-very-secret-value and sk-abcdefghijklmnopqrstuv')
    log.append('credential.rotated', tenant_id='t', actor='u', api_key='plain')
    text = (tmp_path / 'audit.jsonl').read_text()
    assert 'my-very-secret-value' not in text and 'sk-abcdefghijklmnop' not in text and 'plain' not in text
    assert log.verify_chain()
    reopened = AuditLog(tmp_path / 'audit.jsonl')
    assert reopened.verify_chain() and len(reopened.entries(tenant_id='t')) == 2
    reopened._entries[0]['outcome'] = 'tampered'
    assert not reopened.verify_chain()


def _service(now):
    return ApprovalService(clock=lambda: now[0])


def test_approvals_bind_payload_require_humans_and_separate_duties():
    now = [1000.0]
    svc = _service(now)
    requester = Principal('analyst', 't', frozenset({'finance_approver'}))
    a1, a2 = Principal('cfo', 't', frozenset({'finance_approver'})), Principal('ctl', 't', frozenset({'finance_approver'}))
    payload = {'pay': '100.00', 'currency': 'USD', 'to': 'vendor-1'}
    item = svc.request(tenant_id='t', requested_by=requester, action='finance.action', payload=payload, summary='s',
                       rationale='r', uncertainty='u', consequences='c', evidence_snapshot='snap', policy_version='1')
    with pytest.raises(OversightError):
        svc.approve('t', item.approval_id, requester, payload=payload)                 # separation of duties
    with pytest.raises(OversightError):
        svc.approve('t', item.approval_id, Principal('model:gpt', 't', frozenset({'finance_approver'})), payload=payload)
    with pytest.raises(OversightError):
        svc.approve('t', item.approval_id, a1, payload=dict(payload, pay='999.00'))   # payload-bound
    with pytest.raises(OversightError):
        svc.approve('other', item.approval_id, Principal('x', 'other', frozenset({'finance_approver'})), payload=payload)
    assert svc.approve('t', item.approval_id, a1, payload=payload).state is ApprovalState.PENDING
    with pytest.raises(OversightError):
        svc.approve('t', item.approval_id, a1, payload=payload)                        # same approver twice
    assert svc.approve('t', item.approval_id, a2, payload=payload).state is ApprovalState.APPROVED
    with pytest.raises(OversightError):
        svc.authorize_execution('t', item.approval_id, executor=requester, payload=dict(payload, to='vendor-2'),
                                policy_version='1')
    with pytest.raises(OversightError):
        svc.authorize_execution('t', item.approval_id, executor=requester, payload=payload, policy_version='2')
    assert svc.authorize_execution('t', item.approval_id, executor=requester, payload=payload,
                                   policy_version='1').state is ApprovalState.CONSUMED
    with pytest.raises(OversightError):   # idempotent: consumed once
        svc.authorize_execution('t', item.approval_id, executor=requester, payload=payload, policy_version='1')
    assert svc.audit.verify_chain() and len(svc.history('t', item.approval_id)) >= 5


def test_approvals_expire_escalate_and_track_revoked_roles():
    now = [0.0]
    roles = {'dr-a': frozenset({'physician'})}
    svc = ApprovalService(clock=lambda: now[0], role_resolver=lambda tenant, who: roles.get(who, frozenset()))
    nurse = Principal('nurse', 't', frozenset({'nurse'}))
    item = svc.request(tenant_id='t', requested_by=nurse, action='healthcare.action', payload={'x': 1}, summary='s',
                       rationale='r', uncertainty='u', consequences='c', evidence_snapshot=None, policy_version='1')
    dr = Principal('dr-a', 't', frozenset({'physician'}))
    svc.approve('t', item.approval_id, dr, payload={'x': 1})
    roles['dr-a'] = frozenset()
    with pytest.raises(OversightError, match='no longer holds'):
        svc.authorize_execution('t', item.approval_id, executor=nurse, payload={'x': 1}, policy_version='1')
    late = svc.request(tenant_id='t', requested_by=nurse, action='healthcare.review', payload={'y': 1}, summary='s',
                       rationale='r', uncertainty='u', consequences='c', evidence_snapshot=None, policy_version='1')
    now[0] = 10 ** 6
    assert svc.get('t', late.approval_id).state is ApprovalState.EXPIRED
    urgent = svc.request(tenant_id='t', requested_by=nurse, action='healthcare.review', payload={'z': 1}, summary='red flag',
                         rationale='r', uncertainty='u', consequences='c', evidence_snapshot=None, policy_version='1',
                         priority='urgent')
    assert svc.pending('t')[0].approval_id == urgent.approval_id
    escalated = svc.escalate('t', urgent.approval_id, Principal('dr-b', 't', frozenset({'physician'})), reason='complex')
    assert escalated.required_role == 'attending_physician'


def test_every_future_domain_is_reported_honestly():
    future = [d for d, (status, _) in DOMAIN_STATUS.items() if status is DomainStatus.FUTURE]
    assert IntelligenceDomain.CAUSAL in future and IntelligenceDomain.PROBABILISTIC in future
    assert set(DOMAIN_STATUS) == set(IntelligenceDomain)

"""Derive assist and the orchestrated Derive engines: the external model proposes, Derive decides.

The scripted proposals for Collatz and Goldbach were written by Claude acting as the external model, including
false proposals that Derive must catch. No network and no database.
"""
from types import SimpleNamespace

import pytest

from cpu_llm.compound.claims import Snapshot
from cpu_llm.compound.hybrid import validate_hybrid
from cpu_llm.compound.intent import _classify_one
from cpu_llm.compound.orchestrator import run_orchestrated
from cpu_llm.compound.policy import DataClass, DisclosurePolicy, Feature, FeatureFlags, TenantPolicy
from cpu_llm.compound.providers import ProviderConfig, ProviderKind, ProviderRegistry, ScriptedProvider
from cpu_llm.compound.services import CompoundServices
from cpu_llm.derive_assist import MAX_PROPOSALS, assist, format_assist, open_problem
from cpu_llm.derive_kb import load_kb
from cpu_llm.derive_node import load_rules

COLLATZ = 'Prove the Collatz conjecture'
GOLDBACH = 'Prove that every even integer greater than 2 is the sum of two primes'
ROUND1 = {
    COLLATZ: dict(proposals=[
        dict(statement='Show 3*(2*k + 1) + 1 is even', role='lemma', relation='odd step is followed by a halving'),
        dict(statement='Show (3*(2*k + 1) + 1)/2 = 3*k + 2', role='lemma', relation='combined odd step'),
        dict(statement='Show 4**k - 1 is divisible by 3', role='lemma', strategy_hint='factoring',
             relation='(4^k - 1)/3 is the odd predecessor of 4^k'),
        dict(statement='Show 3*k + 1 is even', role='necessary_condition', relation='false on purpose'),
        dict(statement='Every Collatz sequence reaches 1', role='reformulation', relation='the conjecture itself'),
    ], missing_concepts=['mathematical induction', 'stopping time']),
    GOLDBACH: dict(proposals=[
        dict(statement='Show (2*a + 1) + (2*b + 1) is even', role='necessary_condition', relation='odd + odd'),
        dict(statement='Show (6*k + 5)**2 - 1 is divisible by 24', role='lemma', relation='p^2 - 1 for p > 3'),
        dict(statement='Show (2*a + 1) + (2*b + 1) is odd', role='lemma', relation='false on purpose'),
    ], missing_concepts=['prime number', 'prime counting function']),
}
ROUND2 = {
    COLLATZ: dict(proposals=[dict(statement='Show 3*(4*k + 1) + 1 is divisible by 4', role='lemma',
                                  relation='rewritten after the failures', strategy_hint='residues')]),
    GOLDBACH: dict(proposals=[dict(statement='Show (2*a + 1) + (2*b + 1) - 2 is even', role='lemma',
                                   relation='rewritten after the refutation')]),
}


@pytest.fixture(scope='module')
def kb():
    return load_kb()


@pytest.fixture(scope='module')
def rules(kb):
    return load_rules(kb)


def scripted(problem):
    def propose(task):
        return (ROUND1 if task['round'] == 1 else ROUND2)[problem]
    return propose


@pytest.mark.parametrize('problem', [COLLATZ, GOLDBACH])
def test_an_open_problem_stays_open_and_every_proposal_is_checked(problem, kb, rules):
    seen = []

    def propose(task):
        seen.append(task)
        return scripted(problem)(task)
    receipt = assist(problem, propose, kb=kb, rules=rules)
    assert receipt['status'] == 'open_problem' and receipt['open_problem'] in ('collatz', 'goldbach')
    assert receipt['direct']['status'] == 'needs_clarification'
    statuses = {p['statement']: p['status'] for p in receipt['proposals']}
    # Round two received the failures with Derive's reasons and rewrote them.
    assert len(seen) == 2 and seen[1]['previous_failures']
    assert all(f['reason'] for f in seen[1]['previous_failures'])
    assert {p['round'] for p in receipt['proposals']} == {1, 2}
    # Labels follow Derive, never the model's role.
    for item in receipt['proposals']:
        assert item['verified'] is (item['status'] == 'derived')
    assert receipt['false_proposals_caught'] == 1
    if problem == COLLATZ:
        assert statuses['Show 4**k - 1 is divisible by 3'] == 'derived'
        assert statuses['Show 3*k + 1 is even'] == 'refuted'
        assert statuses['Every Collatz sequence reaches 1'] == 'needs_clarification'
        assert receipt['kb_coverage']['missing'] == ['stopping time']
        assert 'curated-difference-of-powers' in receipt['kb_coverage']['curated_rules_used']
    else:
        assert statuses['Show (6*k + 5)**2 - 1 is divisible by 24'] == 'derived'
        assert statuses['Show (2*a + 1) + (2*b + 1) is odd'] == 'refuted'
        assert receipt['kb_coverage']['missing'] == ['prime counting function']


def test_a_settled_problem_needs_no_external_call(kb, rules):
    calls = []
    receipt = assist('Show 4**k - 1 is divisible by 3', lambda task: calls.append(task), kb=kb, rules=rules)
    assert receipt['status'] == 'derived' and receipt['external'] == 'not_needed' and calls == []
    refuted = assist('Show 3*k + 1 is even', lambda task: calls.append(task), kb=kb, rules=rules)
    assert refuted['status'] == 'refuted' and calls == []


def test_a_derived_formalization_does_not_derive_the_worded_problem(kb, rules):
    worded = 'Prove that the sum of two odd integers is even'
    receipt = assist(worded, lambda task: dict(proposals=[dict(
        statement='Show (2*a + 1) + (2*b + 1) is even', role='formalization', relation='the same statement')]),
        kb=kb, rules=rules)
    assert receipt['open_problem'] is None
    assert receipt['status'] == 'lemmas_derived'          # never 'derived': the translation is not checked
    assert receipt['proposals'][0]['status'] == 'derived'


def test_malformed_and_oversized_responses_are_bounded(kb, rules):
    flood = dict(proposals=[dict(statement=f'Show {i}*k + {i}*k = {2 * i}*k') for i in range(1, 40)]
                 + ['not a dict', dict(statement='x' * 400), dict(role='lemma')])
    receipt = assist('Prove that sqrt(2) is irrational', lambda task: flood, kb=kb, rules=rules, max_rounds=5)
    assert len(receipt['proposals']) <= MAX_PROPOSALS * 2 and len(receipt['rounds']) <= 2
    none = assist('Prove that sqrt(2) is irrational', lambda task: None, kb=kb, rules=rules)
    assert none['status'] == 'needs_clarification' and none['proposals'] == []


def test_open_problem_names():
    assert open_problem('Is the 3n + 1 problem solved?') == 'collatz'
    assert open_problem('Every even number greater than 2 is a sum of two primes') == 'goldbach'
    assert open_problem('Prove the twin prime conjecture') == 'twin_prime'
    assert open_problem('Prove the Erdős–Straus conjecture') == 'erdos_straus'
    assert open_problem('Prove 4/n = 1/x + 1/y + 1/z for every n >= 2') == 'erdos_straus'
    assert open_problem('Show (2*a + 1) + (2*b + 1) is even') is None


def test_derive_intent():
    assert _classify_one('Show 4**k - 1 is divisible by 3')[0] == 'derive'
    assert _classify_one(COLLATZ)[0] == 'derive'
    assert _classify_one('derive: Show n**2 - n is even') == ('derive', {'problem': 'Show n**2 - n is even'})
    assert _classify_one('Simplify sin(x)**2 + cos(x)**2')[0] == 'math'
    assert _classify_one('Explain 3*4 = 12')[0] == 'derive'
    assert _classify_one('Explain a*(b + c) = a*b + a*c')[0] == 'derive'
    for text in ('Explain why the sky is blue', 'Explain the 2024 revenue = 10% growth claim'):
        assert _classify_one(text)[0] != 'derive'
    for text in ('Show that even small doses help', 'Verify that the invoice total is correct',
                 'Show me the sales report'):
        assert _classify_one(text)[0] != 'derive'


def app_for(problem, *, external=True, allow=True, roles=('math_reformulator',)):
    flags = FeatureFlags().with_overrides({Feature.EXTERNAL_INTELLIGENCE.value: external})
    services = CompoundServices.create(flags=flags)
    services.snapshot_loader = lambda app, ctx: Snapshot([])
    services.policies.put(TenantPolicy(tenant_id='t1', disclosure=DisclosurePolicy(
        allow_external=allow, allowed_providers=frozenset({'llm'}),
        allowed_data_classes=frozenset({DataClass.PUBLIC, DataClass.INTERNAL}))))
    services.providers = ProviderRegistry()
    cfg = ProviderConfig(provider_id='llm', tenant_id='t1', kind=ProviderKind.SCRIPTED, model='scripted',
                         roles=frozenset(roles))
    adapter = services.providers.add(cfg, adapter=ScriptedProvider(cfg, {'derive_reformulation': lambda r: (
        ROUND1 if r.task['round'] == 1 else ROUND2)[problem]}))
    guard = SimpleNamespace(check=lambda text: SimpleNamespace(decision='allow'))
    app = SimpleNamespace(tenant_id='t1', guard=guard, _compound=services, strict_evidence=False, index=None)
    return app, adapter


def hybrid(**extra):
    return validate_hybrid(dict(mode='cpu_judge', **extra))


def test_the_orchestrator_plans_llm_derive_and_publishes_only_checked_lemmas():
    app, adapter = app_for(COLLATZ)
    result = run_orchestrated(app, COLLATZ, {'mode': 'adaptive'}, hybrid=hybrid(max_calls=4))
    plan = result['orchestration']['plan']
    assert [t['capability'] for t in plan['tasks']] == ['symbolic.llm_derive']
    assert result['answer_status'] == 'partial' and result['derive']['status'] == 'open_problem'
    assert len(adapter.calls) == 2 and adapter.calls[0].purpose == 'derive_reformulation'
    assert adapter.calls[0].evidence == ()                   # only the problem and Derive's own findings leave
    executed = result['orchestration']['executed'][0]
    statuses = list(executed['claim_statuses'].values())
    derived = [p for p in result['derive']['proposals'] if p['status'] == 'derived']
    assert statuses.count('derived') == len(derived)          # never the conjecture itself
    assert result['orchestration']['ledger']['conflicts'] == []
    assert 'It is not proved here' in result['reply']['text']


@pytest.mark.parametrize('kwargs, strict', [(dict(external=False), False), (dict(allow=False), False),
                                            (dict(), True), (dict(roles=('producer',)), False)])
def test_derive_makes_no_external_call_when_not_allowed(kwargs, strict):
    app, adapter = app_for(GOLDBACH, **kwargs)
    result = run_orchestrated(app, GOLDBACH, {'mode': 'adaptive'}, strict=strict, hybrid=hybrid())
    # A provider without the math_reformulator role is never asked to reformulate (the generic hybrid producer
    # layer may still consult it, and publishes nothing it cannot verify).
    assert [c for c in adapter.calls if c.purpose == 'derive_reformulation'] == []
    assert adapter.calls == []                             # nor is the generic producer: Derive handled it
    if not strict and not kwargs:
        assert result['hybrid']['status'] == 'handled_by_node'
    if strict:
        assert result['answer_status'] == 'unsupported'
    else:
        assert result['derive']['status'] == 'open_problem' and result['derive']['proposals'] == []


def test_the_cpu_engine_serves_derive_without_hybrid_options():
    app, adapter = app_for(COLLATZ, external=False)
    result = run_orchestrated(app, 'Show 4**k - 1 is divisible by 3', {'mode': 'adaptive'})
    assert [t['capability'] for t in result['orchestration']['plan']['tasks']] == ['symbolic.derive']
    assert result['answer_status'] == 'derived_inference' and adapter.calls == []
    assert result['derive']['direct']['representation'] == 'factoring'


# Erdős–Straus: 4/n = 1/x + 1/y + 1/z. Families proposed (Claude acting as the model, with a search helper) for
# residue classes; together they cover every class mod 840 coprime to 840 except Mordell's six.
ERDOS_STRAUS_FAMILIES = [
    (4, 3, 'k + 1', '4*k**2 + 7*k + 4', '(k + 1)*(4*k + 3)*(4*k**2 + 7*k + 4)'),
    (8, 5, '2*(k + 1)', '2*(k + 1)*(8*k + 5)', '(k + 1)*(8*k + 5)'),
    (12, 5, '3*k + 2', '(k + 1)*(12*k + 5)', '(k + 1)*(3*k + 2)*(12*k + 5)'),
    (20, 13, '5*(k + 1)', '5*(3*k + 2)*(20*k + 13)', '5*(k + 1)*(3*k + 2)'),
    (20, 17, '5*(k + 1)', '10*(k + 1)*(20*k + 17)', '2*(k + 1)*(20*k + 17)'),
    (28, 13, '7*k + 5', '2*(2*k + 1)*(7*k + 5)', '2*(2*k + 1)*(7*k + 5)*(28*k + 13)'),
    (28, 17, '7*k + 6', '(k + 1)*(28*k + 17)', '(k + 1)*(7*k + 6)*(28*k + 17)'),
    (56, 33, '2*(7*k + 5)', '2*(k + 1)*(56*k + 33)', '(k + 1)*(7*k + 5)*(56*k + 33)'),
]


def test_erdos_straus_families_are_derived_and_the_conjecture_stays_open(kb, rules):
    from math import gcd
    statements = [f'Show 4/({m}*k + {r}) = 1/({x}) + 1/({y}) + 1/({z})' for m, r, x, y, z in ERDOS_STRAUS_FAMILIES]
    wrong = 'Show 4/(840*k + 1) = 1/(210*k + 1) + 1/(840*k + 1) + 1/((210*k + 1)*(840*k + 1))'
    receipt = assist('Prove the Erdős–Straus conjecture', lambda task: dict(proposals=[
        dict(statement=s, role='special_case') for s in statements[:7]] + [dict(statement=wrong, role='lemma')],
        missing_concepts=['egyptian fraction', 'unit fraction', 'quadratic residue']),
        kb=kb, rules=rules)
    assert receipt['status'] == 'open_problem' and receipt['open_problem'] == 'erdos_straus'
    statuses = {p['statement']: p['status'] for p in receipt['proposals']}
    assert all(statuses[s] == 'derived' for s in statements[:7])
    assert statuses[wrong] == 'refuted' and receipt['false_proposals_caught'] == 1
    assert receipt['kb_coverage']['missing'] == []        # the concepts the model asked for are now defined
    last = assist(statements[7], None, kb=kb, rules=rules)
    assert last['status'] == 'derived'
    # Coverage of the derived families, computed here (not claimed by the model): Mordell's six classes remain.
    covered = {t for t in range(840) for m, r, *_ in ERDOS_STRAUS_FAMILIES if t % m == r}
    left = sorted(t for t in range(840) if gcd(t, 840) == 1 and t not in covered)
    assert left == [1, 121, 169, 289, 361, 529]


def test_the_combined_loop_computes_screens_and_derives(kb, rules):
    """Math node and Derive together: probes return as observations; false statements never reach Derive."""
    seen = []

    def propose(task):
        seen.append(task)
        if task['round'] == 1:
            return dict(proposals=[
                dict(probe=dict(name='collatz', to=20_000), role='computation'),
                dict(statement='Show 3*(2*k + 1) + 1 is even', role='lemma'),
                dict(statement='Show (3*k + 1)/2 = 3*k', role='lemma', relation='false on purpose'),
                dict(probe=dict(name='open(\"/etc/passwd\")', to=5)),
            ])
        return dict(proposals=[dict(statement='Show 3*(4*k + 1) + 1 is divisible by 4', role='lemma')])
    receipt = assist(COLLATZ, propose, kb=kb, rules=rules)
    assert receipt['status'] == 'open_problem'
    items = {p['statement']: p for p in receipt['proposals']}
    computed = items['probe collatz on [1, 20000]']
    assert computed['status'] == 'computed' and computed['checked_by'] == 'math_node'
    assert computed['verified'] is False                       # evidence for the range, never a proof
    wrong = items['Show (3*k + 1)/2 = 3*k']
    assert wrong['status'] == 'refuted' and wrong['checked_by'] == 'math_node' and wrong['counterexample']
    assert items['Show 3*(2*k + 1) + 1 is even']['checked_by'] == 'derive'
    assert receipt['rounds'][0]['rejected'] == 1               # the unknown probe never runs
    assert receipt['caught_by_math_node'] == 1 and receipt['computations'] == 1
    assert len(seen) == 2 and seen[1]['observations'][0]['probe']['probe'] == 'collatz'
    assert 'erdos_straus' in seen[0]['probes']
    assert 'evidence, not proof' in format_assist(receipt)


def test_the_engine_publishes_a_computation_only_for_its_range():
    from cpu_llm.compound.engines.derive import _receipt
    from cpu_llm.compound.schemas import EpistemicStatus
    assisted = assist(COLLATZ, lambda task: dict(proposals=[dict(probe=dict(name='collatz', to=500))])
                      if task['round'] == 1 else None)
    engine = SimpleNamespace(manifest=SimpleNamespace(version='1.0.0'))
    task = SimpleNamespace(capability_id='symbolic.llm_derive', task_id='t', typed_input={})
    receipt = _receipt(engine, SimpleNamespace(snapshot_id='s'), task, assisted, 0.0)
    [claim] = receipt.claims
    assert claim.status == EpistemicStatus.COMPUTED_VERIFIED and claim.text.startswith('Computed, for this range')
    assert claim.conditions and receipt.typed_output['derive']['computations'] == 1
    assert receipt.answer_status == 'partial'                  # the conjecture itself stays open

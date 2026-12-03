"""Phase 2 (Design 01): Meta-Intelligence Orchestrator with fake engines (no database)."""
import threading
import time
from types import SimpleNamespace

import pytest

from cpu_llm.access import CallerContext, TenantNotFoundError
from cpu_llm.compound.domains import IntelligenceDomain as D
from cpu_llm.compound.engines.cpu_nodes import legacy_receipt
from cpu_llm.compound.orchestrator import run_orchestrated, validate_orchestration
from cpu_llm.compound.registry import FunctionEngine, manifest
from cpu_llm.compound.services import CompoundServices
from cpu_llm.pipeline import Appliance


class Guard:
    def check(self, text):
        return SimpleNamespace(decision='block' if 'forbidden' in text else 'allow')


def answered(quote, doc='aster-p0001'):
    return dict(status='answered', answer_status='answered', reply=dict(text=quote),
                answer_evidence=[dict(document_id=doc, quote=quote, start=0, end=len(quote))])


def node(cid, types, respond, **values):
    m = manifest(cid, '1.0', values.pop('domain', D.DETERMINISTIC), types, cid, **values)

    def run(ctx, task, services):
        started = time.perf_counter()
        return legacy_receipt(task, '1.0', respond(task), ctx=ctx, started=started)
    return FunctionEngine(m, run)


def make(engines, **flags):
    services = CompoundServices.create(register_defaults=False)
    for engine in engines:
        services.registry.register(engine)
    app = SimpleNamespace(tenant_id='t1', guard=Guard(), _compound=services, strict_evidence=False)
    return app, services


FACTS = {
    'What color is the Aster?': answered('The Aster is blue.'),
    'How tall is the Aster?': answered('The Aster is 12 meters tall.', 'a-p0001'),
    'How tall is the Aster really?': answered('The Aster is 15 meters tall.', 'b-p0001'),
}


def core(**values):
    def respond(task):
        query = task.typed_input['query']
        if task.typed_input.get('deep') and 'obscure' in query:
            return answered('The obscure fact is stated in the appendix.', 'appendix-p0009')
        if 'obscure' in query:
            return dict(status='insufficient_evidence', answer_status='insufficient_evidence',
                        reply=dict(text='The sources do not say.'), answer_evidence=[])
        if 'calculate' in query.casefold():
            return dict(status='answered', answer_status='answered', reply=dict(text='3 plus 4 is 7.'),
                        answer_evidence=[])
        for key in sorted(FACTS, key=len, reverse=True):
            if query.casefold().startswith(key.casefold().rstrip('?')):
                return FACTS[key]
        return answered('Generic quote.')
    return node('core.answer', ['factual', 'comparison', 'arithmetic'], respond, priority=10, **values)


def strict_node():
    return node('core.strict_evidence', ['strict_lookup'],
                lambda task: answered('The Aster is blue.'), strict_compatible=True, priority=5)


def frontier_node():
    hyps = [dict(id=f'h{i}', text=f'X{i} may constrain Z through Y{i}.',
                 citations=[dict(document_id=f'd{i}-p0001', quote=f'X{i} limits Y{i}.', start=0, end=10)])
            for i in range(4)]
    return node('discovery.frontier', ['frontier', 'research'], lambda task: dict(
        status='hypotheses', answer_status='hypotheses', reply=dict(text='Four hypotheses.'),
        frontier=dict(hypotheses=hyps), answer_evidence=[]), hypothesis=True, domain=D.DISCOVERY, priority=40)


def deepen_node(seen):
    def respond(task):
        seen.append(task.typed_input['hypothesis']['id'])
        return dict(status='deepened', answer_status='deepened', reply=dict(text='Deepened ' + task.typed_input['hypothesis']['id']),
                    deepen=dict(hypothesis=task.typed_input['hypothesis']), answer_evidence=[])
    return node('discovery.deepen', ['deepen'], respond, hypothesis=True, domain=D.DISCOVERY, priority=45)


def test_option_validation():
    assert validate_orchestration(None) is None and validate_orchestration({'mode': 'legacy'}) is None
    assert validate_orchestration(True)['mode'] == 'adaptive'
    for bad in ({'mode': 'chaos'}, {'mode': 'adaptive', 'rockets': 1}, 'yes', {'deepen_top': 9}):
        with pytest.raises(ValueError):
            validate_orchestration(bad)


def test_single_task_returns_the_standalone_response_with_a_sidecar_and_a_stable_plan():
    app, _ = make([core()])
    first = run_orchestrated(app, 'What color is the Aster?', {'mode': 'adaptive'})
    second = run_orchestrated(app, 'What color is the Aster?', {'mode': 'adaptive'})
    assert first['answer_status'] == 'answered' and first['reply']['text'] == 'The Aster is blue.'
    side = first['orchestration']
    assert side['response_owner'] == 'meta_orchestrator' and side['hypotheses_promoted'] == 0
    assert side['plan']['tasks'][0]['capability'] == 'core.answer'
    assert side['plan_digest'] == second['orchestration']['plan_digest']
    assert side['decision_digest'] == second['orchestration']['decision_digest']


def test_compound_prompt_is_decomposed_and_each_section_is_labelled():
    app, _ = make([core()])
    result = run_orchestrated(app, 'What color is the Aster? Also, calculate 3 plus 4.', {'mode': 'adaptive'})
    assert [t['capability'] for t in result['orchestration']['plan']['tasks']] == ['core.answer', 'core.answer']
    assert result['answer_status'] == 'answered'
    assert '[Source-backed] The Aster is blue.' in result['reply']['text']
    assert len(result['task_results']) == 2


def test_aligned_contradictions_are_quarantined_and_both_sides_shown():
    app, _ = make([core()])
    result = run_orchestrated(app, 'How tall is the Aster? How tall is the Aster really?', {'mode': 'adaptive'})
    assert result['answer_status'] == 'conflicting'
    assert 'The Aster is 12 meters tall.' in result['reply']['text'] and 'The Aster is 15 meters tall.' in result['reply']['text']
    conflicts = result['orchestration']['ledger']['conflicts']
    assert len(conflicts) == 1 and conflicts[0]['kind'] == 'value'


def test_missing_evidence_triggers_one_targeted_deeper_retrieval():
    app, _ = make([core()])
    result = run_orchestrated(app, 'What is the obscure fact?', {'mode': 'adaptive'})
    side = result['orchestration']
    assert [f['task_id'] for f in side['follow_ups']] == ['q1.core.answer.deep']
    assert side['superseded_by_follow_up'] == 'q1.core.answer.deep'
    assert result['answer_status'] == 'answered' and result['answer_evidence'][0]['document_id'] == 'appendix-p0009'


def test_strict_mode_plans_only_strict_engines_and_refuses_hypothesis_routes():
    app, _ = make([core(), strict_node(), frontier_node()])
    result = run_orchestrated(app, 'What color is the Aster? Frontier: AI energy bottlenecks.', {'mode': 'adaptive'},
                              strict=True)
    tasks = result['orchestration']['plan']['tasks']
    assert {t['capability'] for t in tasks} == {'core.strict_evidence'}
    gaps = result['orchestration']['plan']['gaps']
    assert gaps and 'Strict evidence mode disables frontier' in gaps[0]['reason']
    assert 'UNVERIFIED_HYPOTHESIS' not in result['reply']['text']


def test_budget_exhaustion_accounts_for_every_planned_task():
    app, _ = make([core()])
    result = run_orchestrated(app, 'What color is the Aster? How tall is the Aster?',
                              {'mode': 'adaptive', 'max_node_calls': 1})
    side = result['orchestration']
    assert side['stop_reason'] == 'budget:node_calls'
    assert result['answer_status'] == 'partial' and result['incomplete']
    assert len(side['executed']) == 2 and side['executed'][1]['status'] == 'budget_exhausted'


def test_engine_failures_become_scrubbed_receipts():
    def boom(task):
        raise RuntimeError('provider said sk-ant-abcdefghijklmnopqrstuvwx is invalid')
    app, _ = make([node('core.answer', ['factual'], boom)])
    result = run_orchestrated(app, 'What color is the Aster?', {'mode': 'adaptive'})
    executed = result['orchestration']['executed'][0]
    assert executed['status'] == 'failed' and 'sk-ant-abcdef' not in str(result)


def test_concurrency_safe_engines_run_in_parallel_and_merge_in_stable_order():
    active, peak, lock = [0], [0], threading.Lock()

    def slow(task):
        with lock:
            active[0] += 1
            peak[0] = max(peak[0], active[0])
        time.sleep(0.2)
        with lock:
            active[0] -= 1
        return dict(status='computed', answer_status='computed', reply=dict(text='ok ' + task.task_id))
    app, _ = make([node('symbolic.math', ['math'], slow, concurrency_safe=True, domain=D.SYMBOLIC)])
    result = run_orchestrated(app, 'Math: 2 + 2. Math: 3 + 3.', {'mode': 'adaptive', 'max_parallel': 2})
    assert peak[0] == 2
    assert [r['task_id'] for r in result['orchestration']['executed']] == ['q1.symbolic.math', 'q1b.symbolic.math']
    assert result['answer_status'] == 'computed'


def test_research_mode_deepens_leading_frontier_candidates_and_never_promotes():
    seen = []
    app, _ = make([core(), frontier_node(), deepen_node(seen)])
    result = run_orchestrated(app, 'Frontier: AI energy bottlenecks.', {'mode': 'research', 'deepen_top': 2})
    assert seen == ['h0', 'h1']
    assert result['answer_status'] == 'hypotheses'
    assert result['reply']['text'].count('[UNVERIFIED_HYPOTHESIS]') == 3
    assert result['orchestration']['ledger']['hypotheses_promoted'] == 0


def test_disabled_domain_assistant_is_reported_and_never_impersonated():
    app, _ = make([core()])
    result = run_orchestrated(app, 'The patient has chest pain and fever; what are the differential considerations?',
                              {'mode': 'adaptive'})
    assert result['orchestration']['plan']['tasks'] == []
    assert result['answer_status'] == 'unsupported'
    assert 'No eligible engine' in result['reply']['text']


def test_guard_and_tenant_isolation_apply_before_any_engine():
    calls = []
    app, _ = make([node('core.answer', ['factual'], lambda t: calls.append(t) or answered('x'))])
    assert run_orchestrated(app, 'forbidden question', {'mode': 'adaptive'})['answer_status'] == 'blocked'
    other = CallerContext.make('other-tenant', 'u', ['a-p'])
    with pytest.raises(TenantNotFoundError):
        run_orchestrated(app, 'What color is the Aster?', {'mode': 'adaptive'}, caller=other)
    assert calls == []


def test_public_ask_routes_only_explicit_opt_in_and_rejects_combined_specialists():
    app, _ = make([core()])
    result = Appliance.ask(app, 'What color is the Aster?', orchestration={'mode': 'adaptive'})
    assert result['orchestration']['mode'] == 'adaptive'
    with pytest.raises(ValueError, match='standalone'):
        Appliance.ask(app, 'What color is the Aster?', orchestration=True, frontier=True)
    with pytest.raises(ValueError):
        Appliance.ask(app, 'What color is the Aster?', orchestration={'mode': 'nope'})


def synthesis_node(seen):
    def respond(task):
        seen.append(task.typed_input.get('topic'))
        return dict(status='hypotheses', answer_status='hypotheses', reply=dict(text='Two synthesized hypotheses.'),
                    answer_evidence=[])
    return node('discovery.synthesis', ['discovery_synthesis'], respond, hypothesis=True, domain=D.DISCOVERY,
                priority=46)


def test_orchestrator_decides_on_synthesis_without_a_prompt_prefix():
    seen = []
    app, _ = make([core(), frontier_node(), synthesis_node(seen)])
    result = run_orchestrated(app, 'Frontier: AI energy bottlenecks.', {'mode': 'research', 'deepen_top': 0})
    assert seen == ['AI energy bottlenecks']
    assert any(f['goal'] == 'discovery_synthesis' for f in result['orchestration']['follow_ups'])
    assert 'Two synthesized hypotheses.' in result['reply']['text']
    assert result['orchestration']['ledger']['hypotheses_promoted'] == 0
    # Adaptive mode on a plain Frontier request: the orchestrator does not add synthesis unless asked.
    seen.clear()
    run_orchestrated(app, 'Frontier: AI energy bottlenecks.', {'mode': 'adaptive'})
    assert seen == []
    run_orchestrated(app, 'Frontier: AI energy bottlenecks.', {'mode': 'adaptive', 'synthesis': 'always'})
    assert seen == ['AI energy bottlenecks']
    seen.clear()
    run_orchestrated(app, 'Frontier: AI energy bottlenecks.', {'mode': 'research', 'synthesis': 'never'})
    assert seen == []
    with pytest.raises(ValueError, match='synthesis'):
        validate_orchestration({'synthesis': 'sometimes'})


class Fallback:
    def __init__(self, enabled=True, text='An external guess.'):
        self.enabled, self.text, self.prompts = enabled, text, []

    def generate_text(self, prompt):
        self.prompts.append(prompt)
        return self.text


def test_meta_orchestrator_controls_the_external_fallback():
    app, services = make([core()])
    app.external_llm_fallback = Fallback()
    # Sufficient CPU answer: the fallback is not called.
    result = run_orchestrated(app, 'What color is the Aster?', {'mode': 'adaptive'})
    assert app.external_llm_fallback.prompts == []
    assert result['orchestration']['fallback']['reason'] == 'cpu_answer_sufficient'
    # Default trigger is "unsupported" only, matching the legacy fallback.
    result = run_orchestrated(app, 'What is the obscure fact?', {'mode': 'adaptive'})
    assert result['answer_status'] == 'answered'      # the deep follow-up found it; no fallback
    app2, _ = make([node('core.answer', ['factual'], lambda t: dict(
        status='insufficient_evidence', answer_status='insufficient_evidence',
        reply=dict(text='The sources do not say.'), answer_evidence=[]))])
    app2.external_llm_fallback = Fallback(text='Guess with key sk-ant-ABCDEFGHIJKLMNOPQRSTUV.')
    result = run_orchestrated(app2, 'Who built the Aster?', {'mode': 'adaptive'})
    assert result['orchestration']['fallback']['reason'] == 'status_not_selected'
    result = run_orchestrated(app2, 'Who built the Aster?',
                              {'mode': 'adaptive', 'fallback': {'on': ['insufficient_evidence']}})
    fallback = result['orchestration']['fallback']
    assert fallback['used'] and fallback['cpu_answer_status'] == 'insufficient_evidence'
    assert result['answer_status'] == 'external_unverified'
    text = result['reply']['text']
    assert text.startswith('The sources do not say.') and 'did not verify' in text
    assert 'sk-ant-' not in text and result['answer_evidence'] == []
    assert result['orchestration']['external_calls'][-1]['role'] == 'fallback'
    # Caller can switch it off; strict mode and sensitive domains never call it.
    calls = len(app2.external_llm_fallback.prompts)
    run_orchestrated(app2, 'Who built the Aster?', {'mode': 'adaptive', 'fallback': False})
    run_orchestrated(app2, 'Who built the Aster?', {'mode': 'adaptive', 'fallback': {'on': ['insufficient_evidence']}},
                     strict=True)
    assert len(app2.external_llm_fallback.prompts) == calls
    # A configured but disabled fallback can be enabled per request by the orchestrator option.
    app2.external_llm_fallback = Fallback(enabled=False)
    assert run_orchestrated(app2, 'Who built the Aster?', {'mode': 'adaptive'})['orchestration']['fallback'][
        'reason'] == 'disabled'
    assert run_orchestrated(app2, 'Who built the Aster?', {'mode': 'adaptive', 'fallback': {
        'enabled': True, 'on': ['insufficient_evidence']}})['orchestration']['fallback']['used']
    with pytest.raises(ValueError, match='fallback'):
        validate_orchestration({'fallback': {'on': ['answered']}})


def test_pipeline_span_evidence_becomes_claim_text_and_conflicts_are_detected():
    """The live pipeline cites with ``span`` (not ``quote``); claims and conflict checks must still see the text."""
    from cpu_llm.compound.schemas import EvidenceRef, citation_text
    assert citation_text({'document_id': 'd', 'span': 'Helios measures coronal temperature.'}) == \
        'Helios measures coronal temperature.'
    assert EvidenceRef.from_citation({'document_id': 'd', 'span': 'X is 12.'}).quote == 'X is 12.'

    def spans(text, doc):
        return dict(status='answered', answer_status='answered', reply=dict(text=text),
                    answer_evidence=[dict(document_id=doc, span=text)])
    answers = {'How tall is the Aster?': spans('The Aster is 12 meters tall.', 'a-p0001'),
               'How tall is the Aster really?': spans('The Aster is 15 meters tall.', 'b-p0001')}
    app, _ = make([node('core.answer', ['factual'], lambda t: answers[
        'How tall is the Aster really?' if 'really' in t.typed_input['query'] else 'How tall is the Aster?'])])
    result = run_orchestrated(app, 'How tall is the Aster? How tall is the Aster really?', {'mode': 'adaptive'})
    assert result['answer_status'] == 'conflicting'
    assert result['orchestration']['ledger']['claims'] == 2

"""Paired native-appliance non-regression check; candidate scores are not answers."""
import importlib.util
import json
import os
import re
from collections import Counter
from pathlib import Path
from unittest.mock import patch


def main():
    from cpu_llm.access import CallerContext, source_allowed
    from cpu_llm.documents import SourceDocument
    from cpu_llm.pipeline import Appliance
    from cpu_llm import semantic_understanding_node as sun
    from cpu_llm.semantic_understanding_node import attach_semantic_understanding, eligibility_rejection
    spec = importlib.util.spec_from_file_location('frozen24', Path(__file__).with_name('probe-foundation-24.py'))
    archive = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(archive)
    out = Path('build/semantic-understanding-node')
    out.mkdir(parents=True, exist_ok=True)
    ref = json.loads(archive.FROZEN.read_text(encoding='utf-8'))
    ids = re.findall(r'^### A\d+\. (dev-\d+)$', archive.ARTICLE.read_text(encoding='utf-8'), re.M)
    assert ids == [row['id'] for row in ref['cases']] and len(set(ids)) == 24
    qs = {q['id']: q for q in archive.fetch('dev.json', archive.FILES['dev.json'], out)}
    docs = {d['url']: d for d in archive.fetch('documents.json', archive.FILES['documents.json'], out)}
    questions = [qs[i] for i in ids]
    assert [archive.label(q) for q in questions] == [r['expected'] for r in ref['cases']]
    urls = list(dict.fromkeys(q['url'] for q in questions))
    assert len(urls) == 17
    sources = {url: f'sun-policy-{i+1:02d}' for i, url in enumerate(urls)}
    source_docs = [SourceDocument(sources[u], tuple(filter(None, map(archive.clean, docs[u]['contents'])))) for u in urls]
    rule = 'If an applicant holds the permit, that applicant is permitted to appeal the decision.'
    source_docs.append(SourceDocument('sun-control', (rule,)))
    message = 'Context:\nI am an applicant. I hold the permit.\nQuestions:\nAm I permitted to appeal the decision?'
    assert os.getenv('CPU_LLM_FOUNDATION_MODE') == 'both'
    assert os.getenv('CPU_LLM_SCENARIO_EVIDENCE') == '0'
    receipt = {'protocol': 'same-native-index-paired-shadow-not-reviewed-policy-replay', 'cases': [], 'control': None}
    path = out/'receipt.json'
    def save():
        path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2, default=str), encoding='utf-8')
    def contract(r):
        keys = ('answer_status', 'status', 'answer', 'answer_evidence', 'audit_passed',
                'needs_clarification', 'condition_binding', 'logical_compilation')
        return dict(**{k:r.get(k) for k in keys},
                    reply={k:(r.get('reply') or {}).get(k) for k in ('text','answer_status','answer_evidence')})
    def pair(app, caller, msg, cid, expected=None):
        os.environ['CPU_LLM_SEMANTIC_NODE'] = '0'
        before = app.ask(msg, caller=caller)
        os.environ['CPU_LLM_SEMANTIC_NODE'] = '1'
        # Observe the real post-engine eligibility boundary, including the
        # options and result as seen by SUN. No production gate is bypassed.
        gates = []
        def observed(app_arg, raw, message, baseline, *, context, options, provider=None):
            gates.append(eligibility_rejection(baseline, options) or 'eligible')
            return attach_semantic_understanding(app_arg, raw, message, baseline,
                                                context=context, options=options, provider=provider)
        with patch.object(sun, 'attach_semantic_understanding', side_effect=observed):
            after = app.ask(msg, caller=caller)
        shadow = after.get('semantic_understanding') or {}
        for r in (before, after):
            assert all(source_allowed(p['document_id'], caller.allowed_sources) for p in r.get('passages', []))
            assert r.get('answer_status') != 'unavailable'
        assert 'semantic_understanding' not in before
        if shadow:
            assert shadow['promotion'] == 'blocked' and shadow['index_write'] is False
            assert all(source_allowed(doc, caller.allowed_sources) for doc in shadow.get('source_ids', []))
        a,b = contract(before), contract(after)
        item = dict(id=cid, expected=expected, baseline_label=archive.native_label(before),
                    node_label=archive.native_label(after), baseline_status=before.get('answer_status'),
                    equal=a==b, changed_fields=[k for k in a if a[k]!=b[k]],
                    node_receipt=shadow, gate_trace=gates or ['outer_dispatch_not_reached'])
        print('SUN_CASE='+json.dumps({k:v for k,v in item.items() if k!='node_receipt'} |
              dict(candidate_status=shadow.get('status'), candidate_decision=shadow.get('candidate_decision')),default=str),flush=True)
        return item

    def independent_provider(app, caller, msg):
        # Evaluation only: same native index, parser, source scope and existing
        # checker. This is not a retry of the API response or a promotion.
        unresolved = dict(answer_status='insufficient_evidence', answer=None, answer_evidence=[],
                          reply=dict(text='Independent provider diagnostic only.'))
        probe = attach_semantic_understanding(app, msg, msg, unresolved, context=caller,
                                             options={'realization':'deterministic'})
        shadow = probe.pop('semantic_understanding', {})
        assert probe == unresolved
        if shadow:
            assert shadow['promotion'] == 'blocked' and shadow['index_write'] is False
            assert all(source_allowed(doc, caller.allowed_sources) for doc in shadow.get('source_ids', []))
        trace = shadow.get('trace') or {}
        binding = trace.get('condition_binding') or {}
        root = trace.get('semantic_root_profile') or {}
        compiler = (trace.get('logical_compilation') or {}).get('logical_compiler') or {}
        return dict(receipt_status=shadow.get('status', 'not_invoked'),
                    candidate_replayed=shadow.get('verifier_replayed_candidate', False),
                    candidate_decision=shadow.get('candidate_decision'),
                    foundation_release=shadow.get('foundation_release'),
                    source_count=len(shadow.get('source_ids', [])),
                    root_profile_status=root.get('status'),
                    root_metrics=root.get('metrics', {}),
                    binding_status=binding.get('status'),
                    compiler_goal_status=compiler.get('goal_status'),
                    compiler_assumptions=compiler.get('compiled_assumptions'),
                    compiler_blocked_clauses=compiler.get('blocked_clauses'),
                    compiler_goal_diagnostic=compiler.get('goal_diagnostic'),
                    compiler_scenario_rejections=compiler.get('scenario_rejection_counts'))

    original = os.getenv('CPU_LLM_SEMANTIC_NODE')
    try:
        with Appliance(namespace='semantic-understanding-paired',state_dir=out/'state',small_talk=False) as app:
            ingested = app.ingest(source_docs, consolidate='end')
            assert ingested['documents'] == 18 and ingested['chunks'] > 0
            control = CallerContext.make(app.tenant_id,'sun-control',frozenset({'sun-control-p'}))
            receipt['control'] = pair(app, control, message, 'typed-permission')
            # Independent real provider check, not an app.ask outcome or accuracy count.
            unresolved = dict(answer_status='insufficient_evidence',answer=None,answer_evidence=[],
                              reply=dict(text='Unresolved baseline for adapter integration test.'))
            os.environ['CPU_LLM_SEMANTIC_NODE'] = '1'
            probe = attach_semantic_understanding(app,message,message,unresolved,context=control,
                                                 options={'realization':'deterministic'})
            candidate = probe.pop('semantic_understanding',{})
            receipt['provider_control'] = candidate
            save()
            print('SUN_PROVIDER_CONTROL='+json.dumps(dict(status=candidate.get('status'),
                  replay=candidate.get('verifier_replayed_candidate'),decision=candidate.get('candidate_decision'))),flush=True)
            assert probe == unresolved and candidate.get('verifier_replayed_candidate') is True and candidate.get('candidate_decision')=='yes',candidate
            for case in questions:
                caller = CallerContext.make(app.tenant_id,'sun-paired',frozenset({sources[case['url']]+'-p'}))
                msg = f'Context:\n{case["scenario"]}\nQuestions:\n{case["question"]}'
                row = pair(app, caller, msg, case['id'], archive.label(case))
                row['independent_provider'] = independent_provider(app, caller, msg)
                print('SUN_INDEPENDENT='+json.dumps(dict(id=case['id'], **row['independent_provider']),default=str),flush=True)
                receipt['cases'].append(row)
                save()
    finally:
        if original is None:
            os.environ.pop('CPU_LLM_SEMANTIC_NODE',None)
        else:
            os.environ['CPU_LLM_SEMANTIC_NODE'] = original
    rows = receipt['cases']
    receipt['summary'] = dict(pairs=len(rows), unchanged=sum(r['equal'] for r in rows),
        baseline_exact=sum(r['baseline_label']==r['expected'] for r in rows),
        node_exact=sum(r['node_label']==r['expected'] for r in rows),
        candidate_receipts=dict(Counter(r['node_receipt'].get('status','not_invoked') for r in rows)),
        candidate_replays=sum(bool(r['node_receipt'].get('verifier_replayed_candidate')) for r in rows),
        control_unchanged=receipt['control']['equal'],
        eligibility_reasons=dict(Counter(reason for r in rows for reason in r['gate_trace'])),
        independent_provider_statuses=dict(Counter(r['independent_provider']['receipt_status'] for r in rows)),
        independent_goal_statuses=dict(Counter(str(r['independent_provider']['compiler_goal_status']) for r in rows)),
        independent_candidate_replays=sum(r['independent_provider']['candidate_replayed'] for r in rows),
        root_profile_statuses=dict(Counter(str(r['independent_provider']['root_profile_status']) for r in rows)),
        root_coverage={key:sum(bool(r['independent_provider']['root_metrics'].get(key)) for r in rows)
                       for key in ('query_frames','goal_frames','goal_root_frames','query_root_frames','modal_frames','reference_frames','scope_frames','source_frames','root_alignments')})
    save()
    print('SUN_SUMMARY='+json.dumps(receipt['summary']),flush=True)
    assert len(rows)==24 and all(r['equal'] for r in rows) and receipt['control']['equal'], 'baseline regression'
    assert all(r['independent_provider']['root_profile_status']=='advisory_only' for r in rows), 'root projection unavailable'
    assert receipt['summary']['root_coverage']['query_frames'] > 0, 'root projection has no frames'


if __name__ == '__main__':
    main()


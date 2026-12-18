"""Paired native-appliance diagnostic of the original frozen ConditionalQA 24 IDs.
Not a reproduction of the reviewed-rule benchmark: its approved fixture/index
bundle is absent. Gold labels/evidence are only used by the offline scorer.
"""
import argparse
import hashlib
import html
import importlib.metadata
import json
import os
import re
import subprocess
import time
import urllib.request
from collections import Counter
from pathlib import Path

FILES = {'dev.json': '18897c1134859a6deb23a7368da26d21d6e8d96e',
         'documents.json': '200464ae6568ee6bf6ce3324485be07d6d678b8a'}
BASE = 'https://raw.githubusercontent.com/haitian-sun/ConditionalQA/master/v1_0/'
FROZEN = Path('output/ai-discovery/policy-revisions/policy-24-expanded-partial-rerun.json')
ARTICLE = Path('docs/articles/how-can-ai-apply-policy-without-guessing.md')


def clean(line):
    return ' '.join(html.unescape(re.sub(r'<[^>]*>', '', line)).split())


def blob_sha(data):
    return hashlib.sha1(f'blob {len(data)}\0'.encode() + data).hexdigest()


def fetch(path, expected, root):
    dest = root / path
    if not dest.exists():
        with urllib.request.urlopen(BASE + path, timeout=120) as response:
            dest.write_bytes(response.read())
    data = dest.read_bytes()
    if blob_sha(data) != expected:
        raise RuntimeError(f'Archived input hash mismatch: {path}')
    return json.loads(data)


def label(q):
    if q['not_answerable']:
        return 'insufficient'
    values = {(a.strip().casefold(), bool(c)) for a, c in q['answers']}
    if len(values) != 1:
        raise ValueError(f'Unexpected answer format {q["id"]}')
    a, conditional = values.pop()
    assert a in {'yes', 'no'}
    return 'conditional' if conditional else a


def native_label(result):
    # Conservative: never guess the benchmark label from a quote or a long reply.
    proof=result.get('condition_binding') or {}
    if proof.get('proof_verified') is True and proof.get('status')=='verified_under_assumptions' and proof.get('decision') in {'yes','no'}:
        assert result.get('answer_status')=='derived_inference' and result.get('answer_evidence') and proof.get('conditional_on_user_scenario') is True
        return proof['decision']
    if proof.get('proof_verified') is True and proof.get('status')=='verified_conditional' and proof.get('decision')=='conditional':
        assert proof.get('conditional_implication_only') and proof.get('branches') and result.get('answer_evidence')
        return 'conditional'
    status = result.get('answer_status')
    reply = (result.get('reply') or {}).get('text', '')
    if status in ('insufficient_evidence', 'unsupported'):
        return 'insufficient'
    if status in ('answered', 'derived_inference'):
        direct = re.fullmatch(r'\s*(yes|no|conditional|insufficient)[.!]?\s*', str(reply), re.I)
        if direct:
            return direct.group(1).casefold()
    return None


def evidence_coverage(texts, gold):
    if not gold:
        return None
    clean_texts = [clean(t) for t in texts]
    return sum(any(g in t for t in clean_texts) for g in gold) / len(gold)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', required=True, choices=['off', 'both'])
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--format', choices=['original', 'structured'], default='original')
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    assert os.environ.get('CPU_LLM_FOUNDATION_MODE') == args.mode
    ref = json.loads(FROZEN.read_text(encoding='utf-8'))
    ids = re.findall(r'^### A\d+\. (dev-\d+)$', ARTICLE.read_text(encoding='utf-8'), re.M)
    assert ids == [row['id'] for row in ref['cases']] and len(set(ids)) == 24
    assert sum(row['expected'] == row['full_decision'] for row in ref['cases']) == 18
    qs = {q['id']: q for q in fetch('dev.json', FILES['dev.json'], args.out)}
    docs = {d['url']: d for d in fetch('documents.json', FILES['documents.json'], args.out)}
    questions = [qs[i] for i in ids]
    assert [label(q) for q in questions] == [r['expected'] for r in ref['cases']]
    urls = list(dict.fromkeys(q['url'] for q in questions))
    assert len(urls) == 17
    sources = {url: f'conditional-policy-{i+1:02d}' for i, url in enumerate(urls)}
    from cpu_llm.documents import SourceDocument
    from cpu_llm.pipeline import Appliance
    from cpu_llm.retrieval import default_checkpoint
    from cpu_llm.access import CallerContext, source_allowed
    from cpu_llm.semantic_foundation import interpret
    source_docs = [SourceDocument(sources[url], tuple(filter(None, map(clean, docs[url]['contents'])))) for url in urls]
    receipt = {'mode': args.mode, 'prompt_format': args.format, 'protocol': 'native-scoped-fresh-index-not-reviewed-replay',
               'git_commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip(),
               'archived_input_blobs': FILES, 'checkpoint_sha256': hashlib.sha256(default_checkpoint().read_bytes()).hexdigest(),
               'dependencies': {n: importlib.metadata.version(n) for n in ('cpu-llm','vectorprism','sentence-transformers','torch','spacy')},
               'case_ids': ids, 'documents': len(source_docs), 'cases': [], 'reviewed_baseline_exact': 18}
    path = args.out / 'receipt.json'
    start = time.perf_counter()
    with Appliance(namespace='conditionalqa24-' + args.mode, state_dir=args.out/'state', small_talk=False) as app:
        ingestion = app.ingest(source_docs, consolidate='end')
        receipt['ingest'] = {k:v for k,v in ingestion.items() if isinstance(v, int)}
        assert ingestion['documents'] == 17 and ingestion['chunks'] > 0
        print('CONDITIONAL24_INGEST=' + json.dumps(receipt['ingest']), flush=True)
        for case in questions:
            cid = case['id']
            message = f'{case["question"]} {case["scenario"]}'
            scope = frozenset({sources[case['url']] + '-p'})
            caller = CallerContext.make(app.tenant_id, 'conditionalqa24', scope)
            rows, _ = app.index.strict_source_rows(scope)
            assert rows and all(source_allowed(r['document_id'], scope) for r in rows)
            gold = list(dict.fromkeys(filter(None, map(clean, case['evidences']))))
            # Score only after calls. A fresh immutable namespace permits graph retrieval; explicit as_of disables it.
            p = interpret(message, app.foundation) if app.foundation else None
            hits = app.index.search_allowed(message, scope, top_k=10)
            submitted = message if args.format == 'original' else f'Context:\n{case["scenario"]}\nQuestions:\n{case["question"]}'
            result = app.ask(submitted, caller=caller)
            passages = result.get('passages') or []
            assert all(source_allowed(r['document_id'], scope) for r in [*hits, *passages])
            runtime_status = result.get('answer_status')
            emitted = native_label(result)
            # Any storage unavailable/guard block is recorded, never a successful abstention.
            item = {'id':cid, 'expected':label(case), 'label':emitted, 'status':runtime_status,
                    'label_match':emitted == label(case), 'result_keys':sorted(result), 'reply_keys':sorted(result.get('reply') or {}),
                    'reply_status':(result.get('reply') or {}).get('answer_status'), 'needs_clarification':result.get('needs_clarification'),
                    'result_status':result.get('status'), 'request_plan':result.get('request_plan'), 'reply':(result.get('reply') or {}).get('text'),
                    'audit_passed':result.get('audit_passed'),
                    'answer_evidence':result.get('answer_evidence') or [],
                    'top10_ids':[r['document_id'] for r in hits],
                    'passage_ids':[r['document_id'] for r in passages],
                    'gold_evidence_count':len(gold), 'gold_in_index':evidence_coverage([r['chunk_text'] for r in rows],gold),
                    'top10_evidence_recall':evidence_coverage([r['chunk_text'] for r in hits],gold),
                    'pipeline_evidence_recall':evidence_coverage([r['chunk_text'] for r in passages],gold),
                    'semantic_query_graph':result.get('semantic_query_graph'), 'logical_compilation':result.get('logical_compilation'), 'condition_binding':result.get('condition_binding'), 'binding_status':(result.get('condition_binding') or {}).get('status'), 'binding_proved':(result.get('condition_binding') or {}).get('proof_verified',False), 'foundation_profile':p, 'scenario_route':bool(result.get('scenario_context')), 'scenario_retrieval':result.get('scenario_retrieval'), 'qualified_evidence_count':sum(len(r.get('qualified_evidence') or []) for r in passages), 'base_passage_count':len((result.get('scenario_retrieval') or {}).get('base_ids',[])), 'passage_count':len(passages), 'graph_evidence_count':sum(len(r.get('graph_evidence') or []) for r in passages)}
            receipt['cases'].append(item)
            logical=(item.get('logical_compilation') or {}).get('logical_compiler') or {}
            if logical:
                print('LOGICAL_ADMISSION_CASE='+json.dumps(dict(id=cid,goal=logical.get('goal_status'),
                    goal_reason=logical.get('goal_diagnostic'),candidate_reason=logical.get('candidate_diagnostic'),
                    assumptions=logical.get('compiled_assumptions'),scenario_rejections=logical.get('scenario_rejection_counts'),
                    source_rules=logical.get('stored_rule_candidates'),source_rejections=logical.get('stored_source_rejection_counts'),
                    recall=item['pipeline_evidence_recall']),default=str),flush=True)
            path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2, default=str), encoding='utf-8')
            print('CONDITIONAL24_CASE=' + json.dumps({k:item[k] for k in ('id','expected','label','status','label_match','gold_in_index','top10_evidence_recall','pipeline_evidence_recall','graph_evidence_count','qualified_evidence_count','binding_status','binding_proved','scenario_route','passage_count','reply_status','result_status','needs_clarification')}, default=str), flush=True)
    def mean(key):
        values = [r[key] for r in receipt['cases'] if r[key] is not None]
        return sum(values)/len(values) if values else None
    diagnostics=[(r.get('logical_compilation') or {}).get('logical_compiler') or {} for r in receipt['cases']]
    def sum_reasons(key):
        out=Counter()
        for d in diagnostics: out.update(d.get(key,{}) or {})
        return dict(out)
    receipt['summary'] = {'questions':len(receipt['cases']),
                          'logical_goal_first_rejection_counts':dict(Counter((d.get('goal_diagnostic') or {}).get('reason','none') for d in diagnostics)),
                          'logical_candidate_first_rejection_counts':dict(Counter((d.get('candidate_diagnostic') or {}).get('reason','none') for d in diagnostics)),
                          'logical_scenario_rejection_counts':sum_reasons('scenario_rejection_counts'),
                          'logical_source_rejection_counts':sum_reasons('stored_source_rejection_counts'), 'conservative_label_matches':sum(r['label_match'] for r in receipt['cases']),
                          'unlabeled_replies':sum(r['label'] is None for r in receipt['cases']),
                          'statuses':dict(Counter(r['status'] for r in receipt['cases'])),
                          'top10_evidence_recall':mean('top10_evidence_recall'),
                          'pipeline_evidence_recall':mean('pipeline_evidence_recall'), 'gold_in_index':mean('gold_in_index'),
                          'scenario_routes':sum(r['scenario_route'] for r in receipt['cases']),
                          'shared_graph_routes':sum(bool(r.get('semantic_query_graph')) for r in receipt['cases']),
                          'logical_compiler_routes':sum(bool(r.get('logical_compilation')) for r in receipt['cases']),
                          'logical_compiler_goal_statuses':dict(Counter((r.get('logical_compilation') or {}).get('logical_compiler',{}).get('goal_status') for r in receipt['cases'])),
                          'logical_compiler_admitted_assumptions':sum((r.get('logical_compilation') or {}).get('logical_compiler',{}).get('compiled_assumptions',0) for r in receipt['cases']),
                          'logical_compiler_blocked_clauses':sum(len((r.get('logical_compilation') or {}).get('logical_compiler',{}).get('blocked_clauses',[])) for r in receipt['cases']),
                          'logical_compiler_stored_rule_candidates':sum((r.get('logical_compilation') or {}).get('logical_compiler',{}).get('stored_rule_candidates',0) for r in receipt['cases']),
                          'logical_compiler_verified':sum((r.get('logical_compilation') or {}).get('proof_verified',False) for r in receipt['cases']),
                          'shared_graph_ground_ready':sum((r.get('semantic_query_graph') or {}).get('status')=='ground_ready' for r in receipt['cases']),
                          'shared_graph_query_frames':sum(len((r.get('semantic_query_graph') or {}).get('frames',[])) for r in receipt['cases']),
                          'shared_graph_source_frames':sum((r.get('semantic_query_graph') or {}).get('stored_source_frames',0) for r in receipt['cases']),
                          'shared_graph_advisory_alignments':sum(len((r.get('semantic_query_graph') or {}).get('advisory_alignments',[])) for r in receipt['cases']),
                          'binding_verified':sum(r['binding_proved'] for r in receipt['cases']),
                          'binding_statuses':dict(Counter(r['binding_status'] for r in receipt['cases'])),
                          'binding_wrong_decisions':sum(r['binding_proved'] and not r['label_match'] for r in receipt['cases']),
                          'qualified_candidate_questions':sum(r['qualified_evidence_count']>0 for r in receipt['cases']),
                          'qualified_candidates_total':sum(r['qualified_evidence_count'] for r in receipt['cases']),
                          'foundation_actionable_questions':sum(bool((r['foundation_profile'] or {}).get('variants') or (r['foundation_profile'] or {}).get('lookups') or (r['foundation_profile'] or {}).get('requested')) for r in receipt['cases']),
                          'elapsed_seconds':round(time.perf_counter()-start,1)}
    path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2, default=str), encoding='utf-8')
    print('CONDITIONAL24_SUMMARY=' + json.dumps(receipt['summary']), flush=True)
    assert len(receipt['cases']) == 24
    assert not any(r['status'] == 'unavailable' for r in receipt['cases']), 'storage failure'


if __name__ == '__main__':
    main()

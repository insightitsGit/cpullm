"""Paired native-appliance non-regression check; candidate scores are not answers."""
import importlib.util
from hashlib import sha256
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
    chain_rule = 'If an applicant holds the credential, that applicant holds the permit.'
    source_docs.append(SourceDocument('sun-hop-control', (rule,chain_rule)))
    source_docs.append(SourceDocument('sun-cause-control', ('The impact causes the compression.',
                         'The compression causes the deformation.')))
    # Independent authored multi-axis control; no labels from the policy benchmark.
    source_docs.append(SourceDocument('physics-sun-expansion', (
        'The impact causes the compression.','The compression causes the stress.',
        'The stress causes the strain.','The strain causes the deformation.',
        'The impact causes the heating.','The heating causes the deformation.',
        'The corrosion causes the deformation.')))
    source_docs.append(SourceDocument('biology-sun-expansion', ('The stimulus causes the response.',)))
    if os.getenv('CPU_LLM_COMBINED_RULES')=='1':
        source_docs.append(SourceDocument('sun-exception-control', (
            'The applicant is eligible if the applicant is registered, unless the applicant is suspended.',)))
    if os.getenv('CPU_LLM_CONTEXTUAL_LOGIC_BINDING')=='1':
        source_docs.append(SourceDocument('sun-family-role-control', (
            'The applicant is eligible.','Every applicant who is registered is eligible.')))
    message = 'Context:\nI am an applicant. I hold the permit.\nQuestions:\nAm I permitted to appeal the decision?'
    assert os.getenv('CPU_LLM_FOUNDATION_MODE') == 'both'
    assert os.getenv('CPU_LLM_SCENARIO_EVIDENCE') == '0'
    receipt = {'protocol': 'same-native-index-paired-shadow-not-reviewed-policy-replay', 'cases': [], 'control': None}
    path = out/'receipt.json'
    trace_path=out/'stage-traces.jsonl'
    trace_path.write_text('',encoding='utf-8')
    (out/'deep-traces.jsonl').write_text('',encoding='utf-8')
    frozen_by_id={r['id']:r for r in ref['cases']}
    diagnostic_rows=[]
    def save():
        path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2, default=str), encoding='utf-8')
    def contract(r):
        keys = ('answer_status', 'status', 'answer', 'answer_evidence', 'audit_passed',
                'needs_clarification', 'condition_binding', 'logical_compilation')
        return dict(**{k:r.get(k) for k in keys},
                    reply={k:(r.get('reply') or {}).get(k) for k in ('text','answer_status','answer_evidence')})
    def pair(app, caller, msg, cid, expected=None):
        os.environ['CPU_LLM_SEMANTIC_NODE'] = '0'
        from time import monotonic
        t=monotonic()
        before = app.ask(msg, caller=caller)
        before_ms=round((monotonic()-t)*1000,3)
        os.environ['CPU_LLM_SEMANTIC_NODE'] = '1'
        # Observe the real post-engine eligibility boundary, including the
        # options and result as seen by SUN. No production gate is bypassed.
        gates = []
        def observed(app_arg, raw, message, baseline, *, context, options, provider=None):
            gates.append(eligibility_rejection(baseline, options) or 'eligible')
            return attach_semantic_understanding(app_arg, raw, message, baseline,
                                                context=context, options=options, provider=provider)
        t=monotonic()
        with patch.object(sun, 'attach_semantic_understanding', side_effect=observed):
            after = app.ask(msg, caller=caller)
        after_ms=round((monotonic()-t)*1000,3)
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
                    node_receipt=shadow, gate_trace=gates or ['outer_dispatch_not_reached'],
                    native_contract=dict(before=a,after=b),wall_ms=dict(before=before_ms,after=after_ms),
                    native_route=dict(before=before.get('routing'),after=after.get('routing')),
                    native_sources=[p['document_id'] for p in before.get('passages',[])])
        print('SUN_CASE='+json.dumps({k:v for k,v in item.items() if k not in ('node_receipt','native_contract','native_route','native_sources')} |
              dict(candidate_status=shadow.get('status'), candidate_decision=shadow.get('candidate_decision')),default=str),flush=True)
        return item

    def independent_provider(app, caller, msg):
        # Evaluation only: same native index, parser, source scope and existing
        # checker. This is not a retry of the API response or a promotion.
        unresolved = dict(answer_status='insufficient_evidence', answer=None, answer_evidence=[],
                          reply=dict(text='Independent provider diagnostic only.'))
        with patch.object(app.resonance,'ingest',side_effect=AssertionError('shadow resonance write')) as write,              patch.object(app.resonance,'record_co_activation',side_effect=AssertionError('shadow link write')) as link,              patch.object(app.resonance,'sleep',side_effect=AssertionError('shadow consolidation')) as sleep,              patch.object(app.resonance,'most_related',wraps=app.resonance.most_related) as read:
            probe = attach_semantic_understanding(app, msg, msg, unresolved, context=caller,
                                                 options={'realization':'deterministic'})
            assert not (write.called or link.called or sleep.called), 'shadow resonance mutation'
            ledger_reads=read.call_count
        shadow = probe.pop('semantic_understanding', {})
        assert probe == unresolved
        if shadow:
            assert shadow['promotion'] == 'blocked' and shadow['index_write'] is False
            assert all(source_allowed(doc, caller.allowed_sources) for doc in shadow.get('source_ids', []))
        trace = shadow.get('trace') or {}
        binding = trace.get('condition_binding') or {}
        root = trace.get('semantic_root_profile') or {}
        hops = trace.get('semantic_hops') or {}
        compiler = (trace.get('logical_compilation') or {}).get('logical_compiler') or {}
        metrics=dict(ledger_reads=ledger_reads,receipt_status=shadow.get('status', 'not_invoked'),
                    candidate_replayed=shadow.get('verifier_replayed_candidate', False),
                    candidate_decision=shadow.get('candidate_decision'),
                    foundation_release=shadow.get('foundation_release'),
                    source_count=len(shadow.get('source_ids', [])),
                    root_profile_status=root.get('status'),
                    root_metrics=root.get('metrics', {}),
                    hop_status=hops.get('status','not_invoked'),
                    hop_new_sources=len(hops.get('new_sources',[])),
                    hop_searches=len(hops.get('rounds',[])),
                    hop_verified=hops.get('verified_candidate',False),
                    dynamic_rounds=len(hops.get('dynamic_chains',[])),
                    dynamic_reviews=sum(len(c.get('readings',[])) for c in hops.get('dynamic_chains',[])),
                    domain_mappings=sum(len(c.get('domain_mappings',[])) for c in hops.get('dynamic_chains',[])),
                    expansion_axes=dict(Counter(item.get('expansion_axis') for c in hops.get('dynamic_chains',[]) for item in c.get('candidates',[]))),
                    binding_status=binding.get('status'),
                    compiler_goal_status=compiler.get('goal_status'),
                    modal_candidate_status=(compiler.get('modal_candidate_handoff') or {}).get('status'),
                    modal_candidate_senses=(compiler.get('modal_candidate_handoff') or {}).get('sense_candidates',[]),
                    modal_sense_hops=sum(r["task"]["kind"]=="modal_sense_evidence" for r in hops.get("rounds",[])),
                    contextual_role_status=(compiler.get('contextual_role_binding') or {}).get('status'),
                    contextual_role_matches=len((compiler.get('contextual_role_binding') or {}).get('matches',[])),
                    wisdom_status=(shadow.get('prism_wisdom') or {}).get('status'),
                    wisdom_research_tasks=len((shadow.get('prism_wisdom') or {}).get('research_tasks',[])),
                    compiler_assumptions=compiler.get('compiled_assumptions'),
                    compiler_blocked_clauses=compiler.get('blocked_clauses'),
                    compiler_goal_diagnostic=compiler.get('goal_diagnostic'),
                    compiler_scenario_rejections=compiler.get('scenario_rejection_counts'),
                    blueprint_metrics=((trace.get("semantic_contract") or {}).get("metrics") or {}).get("blueprint",{}),
                    blueprint_hops=sum(r["task"]["kind"]=="semantic_blueprint_lookup" for r in hops.get("rounds",[])))
        return metrics,shadow

    def write_diagnostic(case,row,shadow):
        cid=case['id'];historic=frozen_by_id[cid];trace=shadow.get('trace') or {}
        metrics=row['independent_provider'];hops=trace.get('semantic_hops') or {}
        compiler=(trace.get('logical_compilation') or {}).get('logical_compiler') or {}
        chains=hops.get('dynamic_chains',[])
        language=trace.get('semantic_language_plan') or {}
        ir=language.get('compositional_ir') or {}
        language_summary=dict(modal_stacks=len(ir.get('modals',[])),source_ir_rows=len(language.get('source_ir_summary',[])),
            source_modal_stacks=sum(r.get('modals',0) for r in language.get('source_ir_summary',[])),
            section_rows=len((trace.get('scenario_retrieval',{}).get('section_scope') or {}).get('sources',[])),
            node_readings=[dict(node=n.get('node'),status=n.get('status')) for n in (language.get('node_plan') or {}).get('readings',[])],
            status=language.get('status','missing'),grammar=language.get('grammar'),
            kb_lexicon_source_count=(language.get('kb_lexicon') or {}).get('source_count',0),
            kb_lexicon_matches=len((language.get('kb_lexicon') or {}).get('sources',[])),
            leaves=len(language.get('leaves',[])),compiled_leaves=sum(bool(l.get('atom')) for l in language.get('leaves',[])),
            actions=len(language.get('actions',[])),phrase_masks=len((language.get('lexicon') or {}).get('phrase_masks',[])),
            references=len(language.get('references',[])),targets=[t.get('kind') for t in language.get('search_targets',[])],
            leaf_replays=language.get('leaf_replays',[]))
        contract=trace.get('semantic_contract') or {}
        handoff=compiler.get('semantic_contract_handoff') or {}
        contract_summary=dict(status=contract.get('status','missing'),metrics=contract.get('metrics',{}),
            goals=[g['predicate'] for g in (contract.get('group_a') or {}).get('goals',[])],
            references=[r['status'] for r in (contract.get('group_a') or {}).get('references',[])],
            targets=[t['query'] for t in contract.get('search_targets',[])],handoff=handoff.get('status'),
            hop_rebindings=hops.get('contract_rebindings',[]),
            wisdom_tasks=[t.get('kind') for t in (shadow.get('prism_wisdom') or {}).get('research_tasks',[])])
        if os.getenv('CPU_LLM_STIR_CONTRACT')=='1' and shadow.get('status')=='candidate_ready':
            assert contract.get('schema')=='sun-semantic-contract-v1',(cid,contract_summary)
            assert contract.get('reasoning_admission') is False and contract.get('promotion')=='blocked' and contract.get('index_write') is False,cid
            if compiler:
                assert handoff.get('status')=='existing_compiler_replayed' and handoff.get('reasoning_admission') is False,(cid,handoff)
            print('SUN_CONTRACT_CASE='+json.dumps(dict(id=cid,**contract_summary),default=str),flush=True)
        # Archive annotations are used only here, after the provider returns.
        gold={sha256(archive.clean(e).encode()).hexdigest() for e in case['evidences']}
        fusion=next((e for e in (trace.get('semantic_diagnostics') or {}).get('events',[]) if e['stage']=='retrieval_fusion'),{})
        recall=(trace.get('scenario_retrieval') or {}).get('resonance') or {}
        hashes=lambda refs: {r['source_sha256'] for r in refs}
        base_hashes=hashes(fusion.get('base',[]))
        recall_hashes=hashes(recall.get('sources',[]))
        expanded_hashes=hashes(fusion.get('expanded',[]))
        hop_hashes=hashes(hops.get('new_sources',[]))
        hop_recall_hashes=hashes([ref for r in hops.get('rounds',[]) for ref in r.get('resonance',{}).get('sources',[])])
        coverage=dict(total=len(gold),base=len(gold&base_hashes),
            after_initial_resonance=len(gold&(base_hashes|recall_hashes)),
            expanded=len(gold&expanded_hashes),final=len(gold&(expanded_hashes|hop_hashes)),
            new_initial_resonance=len(gold&(recall_hashes-base_hashes)),
            new_hop_resonance=len(gold&(hop_recall_hashes-expanded_hashes)),
            initial_status=recall.get('status','missing'), ledger_status=recall.get('ledger_status','missing'),
            ledger_reads=metrics['ledger_reads'],
            ledger_hop_statuses=[r.get('resonance',{}).get('ledger_status','guard_blocked') for r in hops.get('rounds',[])],
            hop_statuses=[r.get('resonance',{}).get('status','missing') for r in hops.get('rounds',[])])
        chain_rejections=Counter()
        for chain in chains:
            chain_rejections.update(chain.get('goal_rejections',{}))
        if shadow.get('status')!='candidate_ready':
            first='provider:'+str(shadow.get('status','not_invoked'))
        elif compiler.get('goal_status') not in (None,'compiled'):
            first='goal:'+str((compiler.get('goal_diagnostic') or {}).get('reason','unknown'))
        elif compiler.get('blocked_clauses'):
            first='scenario:unresolved_clauses'
        elif metrics.get('hop_verified') or metrics.get('candidate_replayed'):
            first='verified_shadow_candidate'
        elif compiler.get('incomplete_source_scopes'):
            first='source:incomplete_scope'
        else:
            first='binding:'+str(metrics.get('binding_status','unknown'))
        compact=dict(id=cid,expected=historic['expected'],historical_decision=historic['full_decision'],
                     historical_miss=historic['expected']!=historic['full_decision'],live_gate=row['gate_trace'],
                     first_observed_blocker=first,goal=compiler.get('goal_diagnostic'),
                     assumptions=compiler.get('compiled_assumptions'),scenario_rejections=compiler.get('scenario_rejection_counts'),
                     source_rejections=compiler.get('stored_source_rejection_counts'),stored_rules=compiler.get('stored_rule_candidates'),
                     new_chunks=metrics['hop_new_sources'],chain_rejections=dict(chain_rejections),
                     reviews=metrics['dynamic_reviews'],proof_checks=hops.get('proof_checks',[]),
                     stages=[e['stage'] for e in (trace.get('semantic_diagnostics') or {}).get('events',[])],
                     verified=bool(metrics['candidate_replayed'] or metrics['hop_verified']),
                     evidence_coverage=coverage,language_plan=language_summary,semantic_contract=contract_summary)
        record=dict(schema='sun-benchmark-stage-trace-v1',summary=compact,question=case['question'],scenario=case['scenario'],
                    archived_reviewed_status=historic['status'],archived_reviewed_reply=historic.get('reply'),
                    native_pair=row,independent_shadow=shadow)
        with trace_path.open('a',encoding='utf-8') as f:
            f.write(json.dumps(record,ensure_ascii=False,default=str)+'\n')
        deep=(trace.get('semantic_diagnostics') or {}).get('deep_trace') or {}
        if os.getenv('CPU_LLM_SUN_DEEP_TRACE')=='1':
            assert deep.get('schema')=='sun-deep-trace-v1',cid
            counts=dict(Counter(e['stage'] for e in deep['events']))
            assert counts.get('base_search',0)>0 and counts.get('response_gate',0)==1,(cid,counts)
            compact['deep_trace_counts']=counts
            compact['deep_trace_omitted']=deep['omitted_events']
            with (out/'deep-traces.jsonl').open('a',encoding='utf-8') as f:
                f.write(json.dumps(dict(id=cid,trace=deep),default=str)+'\n')
            print('SUN_DEEP_TRACE='+json.dumps(dict(id=cid,counts=counts,omitted=deep['omitted_events'])),flush=True)
            if os.getenv("CPU_LLM_SUN_RELATION_TRACE")=="1":
                events=deep["events"]
                clauses=[r for e in events if e["stage"]=="source_clause_compilation" for r in e["clauses"]]
                source_reasons=Counter(r["diagnostic"].get("reason","unknown") for r in clauses if r["status"]=="blocked")
                goal_events=[e for e in events if e["stage"]=="compiler_goal_attempt"]
                scenario_events=[dict(span=e["span"],origin=e.get("origin","scenario"),status=e["status"],diagnostic=e["diagnostic"]) for e in events if e["stage"]=="compiler_scenario_clause"]
                admission=[{k:v for k,v in e.items() if k not in ("elapsed_ms","sequence")} for e in events if e["stage"]=="compiler_admission_gate"]
                post=shadow.get("decision_trace") or {}
                if shadow.get("status")=="candidate_ready":
                    assert counts.get("contract_group_a",0)>0 and counts.get("source_clause_compilation",0)>0,(cid,counts)
                    assert goal_events and admission and post.get("schema")=="sun-post-gate-trace-v1",(cid,counts)
                    assert all(e["invalid_spans"]==0 for e in events if e["stage"]=="source_clause_compilation"),cid
                report=dict(id=cid,goal=[dict(status=e["status"],diagnostic=e["diagnostic"],candidate_diagnostic=e["candidate_diagnostic"]) for e in goal_events],
                    scenario_clauses=scenario_events,source_clauses=len(clauses),source_blocked=dict(source_reasons),
                    source_compiled=sum(r["status"]=="compiled" for r in clauses),source_chunks=counts.get("source_clause_compilation",0),
                    new_relation_chunks=counts.get("contract_group_b",0),admission=admission,post_gate=post.get("events",[]),
                    source_structure_kinds=dict(Counter(e["source_structure"]["kind"] for e in events if e["stage"]=="contract_group_b" and "source_structure" in e)),
                    explicit_list_observations=sum(r["diagnostic"].get("reason")=="compiled_explicit_all_list" for r in clauses),
                    identity_observations=next((e.get("identity_observations",[]) for e in events if e["stage"]=="contract_group_a"),[]),
                    omitted=deep["omitted_events"])
                if compact["historical_miss"]:
                    examples=[];seen_reasons=set()
                    for e in events:
                        if e["stage"]!="source_clause_compilation":continue
                        for r in e["clauses"]:
                            reason=r["diagnostic"].get("reason","unknown")
                            if r["status"]!="blocked" or reason in seen_reasons:continue
                            seen_reasons.add(reason)
                            examples.append(dict(document_sha256=e["document_sha256"],span=[r["start"],r["end"]],
                                diagnostic=r["diagnostic"],words=r.get("words",[])[:32]))
                            if len(examples)>=6:break
                        if len(examples)>=6:break
                    report["source_examples"]=examples
                    first_a=next((e for e in events if e["stage"]=="contract_group_a"),{})
                    report["group_a"]={k:first_a.get(k) for k in ("question_frames","references","targets","blockers")}
                compact["relation_trace"]=report
                print("SUN_RELATION_TRACE="+json.dumps(report,default=str),flush=True)

        diagnostic_rows.append(compact)
        print('SUN_TRACE_CASE='+json.dumps(compact,default=str),flush=True)

    def ingest_with_resonance_audit(app):
        # Observe real existing methods, never replace registration behavior.
        import numpy as np
        from cpu_llm.documents import chunks_for
        from cpu_llm.pipeline import resonance_amplitude
        from cpu_llm.word_taxonomy import word_index, tag_id
        from cpu_llm.resonance_groups import split_sentences, content_words
        expected={doc:text for source in source_docs for doc,text in chunks_for(source)}
        amplitudes={}; markers=set(); edges=set()
        actual_ingest=app.resonance.ingest
        actual_link=app.resonance.record_co_activation
        def observe_ingest(key,amplitude,*args,**kwargs):
            result=actual_ingest(key,amplitude,*args,**kwargs)
            markers.add(key)
            if key in expected:
                amplitudes[key]=np.asarray(amplitude,dtype=np.float32).copy()
            return result
        def observe_link(tag,doc,*args,**kwargs):
            result=actual_link(tag,doc,*args,**kwargs)
            edges.add((tag,doc))
            return result
        with patch.object(app.resonance,'ingest',side_effect=observe_ingest), patch.object(app.resonance,'record_co_activation',side_effect=observe_link):
            ingested=app.ingest(source_docs,consolidate='end')
        assert set(ingested['ids'])==set(expected)==set(amplitudes), 'unregistered chunk amplitude'
        ids=sorted(expected)
        vector_rows=[row for i in range(0,len(ids),128) for row in app.index.current_chunks_by_ids(ids[i:i+128])]
        assert {r['document_id'] for r in vector_rows}==set(expected), 'missing current vector'
        for row in vector_rows:
            assert np.allclose(amplitudes[row['document_id']],resonance_amplitude(row['tensor_1024d']),rtol=1e-6,atol=1e-7), 'registered amplitude does not match stored dense core'
        expected_edges={(tag_id(slug,word),doc) for word,slugs in word_index(list(expected.items())).items()
                        for slug,docs in slugs.items() for doc in docs}
        assert expected_edges<=edges and {tag for tag,doc in expected_edges}<=markers, 'missing registered word/vector associations'
        expected_units={(doc,i,sentence) for doc,text in expected.items() for i,sentence in enumerate(split_sentences(text)) if content_words(sentence)}
        actual_units={(u['doc_id'],u['ord'],u['text']) for u in app.resonance_tags._load(None)}
        assert expected_units==actual_units, 'sentence resonance tags missing or stale'
        audit=dict(chunks=len(ids),vector_amplitudes=len(amplitudes),word_coactivations=len(expected_edges),
                   sentence_tags=len(expected_units),dense_core_match=True)
        receipt['ingestion_resonance']=audit
        print('SUN_INGEST_RESONANCE='+json.dumps(audit),flush=True)
        return ingested

    original = os.getenv('CPU_LLM_SEMANTIC_NODE')
    try:
        with Appliance(namespace='semantic-understanding-paired',state_dir=out/'state',small_talk=False,resonance_tags=True) as app:
            ingested = ingest_with_resonance_audit(app)
            assert ingested['documents'] == len(source_docs) and ingested['chunks'] > 0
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
            standalone=app.semantic_understanding(message,caller=control)
            assert standalone.get('execution_mode')=='standalone' and standalone.get('candidate_decision')=='yes',standalone
            assert standalone.get('promotion')=='blocked' and standalone.get('index_write') is False
            denied=app.semantic_understanding(message,caller=CallerContext.make(app.tenant_id,'empty',frozenset()))
            assert denied.get('status')=='access_denied',denied
            receipt['standalone_control']=standalone
            if os.getenv('CPU_LLM_KB_LEXICON_INDEX')=='1':
                refs=app.knowledge_graph.lexicon_candidates('credential',allowed={'sun-hop-control-p'})
                assert any(r['document_id']=='sun-hop-control-p0002' for r in refs),refs
                assert not app.knowledge_graph.lexicon_candidates('credential',allowed={'sun-control-p'})
                print('SUN_KB_WIDE_LEXICON_CONTROL='+json.dumps(dict(scoped_matches=len(refs))),flush=True)
            print('SUN_STANDALONE_CONTROL='+json.dumps(dict(proof=True,decision='yes',promotion='blocked')),flush=True)
            save()
            # Actual dictionary + compiler integration, separate from benchmark labels.
            from cpu_llm.semantic_language_plan import build_language_plan,replay_separable_goals
            from cpu_llm.semantic_query_graph import prompt_graph
            nlp=app.knowledge_graph.semantic_parser()
            compound='Am I permitted to appeal the decision and am I permitted to appeal the ruling?'
            scenario='I am an applicant. I hold the permit.'
            control_rows=app.index.current_chunks_by_ids(['sun-control-p0001'])
            control_graph=app.knowledge_graph.semantic_for_documents(control_rows,allowed={'sun-control-p'})
            language=build_language_plan(compound,scenario,prompt_graph(compound,scenario,nlp),
                control_graph,control_rows,scope={'sun-control-p'},nlp=nlp)
            assert language['replayable'] and len(language['leaves'])==2,language
            replays=replay_separable_goals(language,control_rows,control_graph,scenario,
                                          release=app.foundation.release,scope={'sun-control-p'},nlp=nlp)
            assert replays[0]['proof_verified'] and not replays[1]['proof_verified'],replays
            receipt['language_control']=dict(plan=language,replays=replays)
            save()
            print('SUN_LANGUAGE_CONTROL='+json.dumps(dict(compiled=len(language['leaves']),replays=replays)),flush=True)
            if os.getenv('CPU_LLM_STRUCTURED_QUERY')=='1':
                # Authored conditional question against actual persisted control
                # source; exercise the real specialist boundary, not a mock.
                conditional_msg='Context:\nI am an applicant. I am registered.\nQuestions:\nAm I permitted to appeal the decision if I hold the permit?'
                conditional_probe=attach_semantic_understanding(app,conditional_msg,conditional_msg,unresolved,
                    context=control,options={'realization':'deterministic'})
                conditional_receipt=conditional_probe.pop('semantic_understanding',{})
                assert conditional_probe==unresolved,conditional_probe
                assert conditional_receipt.get('verifier_replayed_candidate') is True and conditional_receipt.get('candidate_decision')=='conditional',conditional_receipt
                conditional_trace=conditional_receipt['trace']
                conditional_binding=conditional_trace['condition_binding']
                assert conditional_binding['conditional_implication_only'] and conditional_binding['branches'][0]['decision']=='yes'
                assert conditional_trace['semantic_language_plan']['conditional_query']['condition']['status']=='hypothetical_condition_not_asserted'
                receipt['structured_query_control']=conditional_receipt
                save()
                print('SUN_STRUCTURED_QUERY_CONTROL='+json.dumps(dict(proof=True,decision='conditional',baseline_unchanged=True)),flush=True)
            if os.getenv('CPU_LLM_COMBINED_RULES')=='1' and os.getenv('CPU_LLM_CONTEXTUAL_REFERENCE')=='1':
                # Real ingestion, parser, standalone and exact source replay.
                exception_caller=CallerContext.make(app.tenant_id,'sun-exception',frozenset({'sun-exception-control-p'}))
                base_context='The applicant is registered. The applicant is active.'
                def exception_run(context):
                    return app.semantic_understanding(f'Context:\n{context}\nQuestions:\nIs that applicant eligible?',caller=exception_caller)
                uncertain=exception_run(base_context)
                assert uncertain.get('candidate_decision')=='conditional',uncertain
                assert uncertain['trace']['semantic_language_plan']['reference_binding']['status']=='request_local_binding'
                assert uncertain['trace']['condition_binding']['branches'][0]['sufficient_conditions']==[('applicant','has_state','suspended',True,'asserted')],uncertain
                permitted=exception_run(base_context+' The applicant is not suspended.')
                assert permitted.get('candidate_decision')=='yes',permitted
                excluded=exception_run(base_context+' The applicant is suspended.')
                assert not excluded.get('verifier_replayed_candidate'),excluded
                if os.getenv('CPU_LLM_PRISM_WISDOM')=='1':
                    w=uncertain['prism_wisdom']
                    assert w['status']=='verified_conditional' and w['promotion']=='blocked',w
                    assert 'if the applicant is not suspended' in w['rendered_text'],w
                    assert w['research_tasks'][0]['atom']==['applicant','has_state','suspended',True,'asserted'],w
                    assert permitted['prism_wisdom']['status']=='verified',permitted
                    assert excluded['prism_wisdom']['status'] not in ('verified','verified_conditional'),excluded
                    explicit=app.prism_wisdom(f'Context:\n{base_context}\nQuestions:\nIs that applicant eligible?',caller=exception_caller)
                    assert explicit['status']=='verified_conditional' and explicit['outcomes']==w['outcomes'],explicit
                    print('SUN_WISDOM_CONTROL='+json.dumps(dict(conditional=True,verified=True,exception_blocks=True,standalone=True,missing_premise=True)),flush=True)
                receipt['contextual_exception_control']=dict(conditional=uncertain,yes=permitted,excluded=excluded)
                save()
                print('SUN_CONTEXTUAL_EXCEPTION_CONTROL='+json.dumps(dict(conditional=True,yes=True,exception_blocks=True)),flush=True)
            if os.getenv('CPU_LLM_CONTEXTUAL_LOGIC_BINDING')=='1':
                from cpu_llm.logical_binding import bind_compiled
                from cpu_llm.semantic_hops import run_semantic_hops
                from cpu_llm.pipeline import _with_graph_paragraphs
                family_scope={'sun-family-role-control-p'}
                family_caller=CallerContext.make(app.tenant_id,'sun-family-role',frozenset(family_scope))
                family_q='Is my mother eligible?'
                family_a='My mother is an applicant. My mother is registered.'
                family_msg=f'Context:\n{family_a}\nQuestions:\n{family_q}'
                family=app.semantic_understanding(family_msg,caller=family_caller)
                assert family['candidate_decision']=='yes' and family['verifier_replayed_candidate'],family
                matches=family['trace']['logical_compilation']['logical_compiler']['contextual_role_binding']['matches']
                assert matches and matches[0]['source']['quote']=='Every applicant who is registered is eligible.',matches
                assert family['prism_wisdom']['status']=='verified',family
                family_seed=app.index.current_chunks_by_ids(['sun-family-role-control-p0001'])
                assert len(family_seed)==1 and family_seed[0]['chunk_text']=='The applicant is eligible.',family_seed
                family_graph=app.knowledge_graph.semantic_for_documents(family_seed,allowed=family_scope)
                initial=bind_compiled(family_seed,family_graph,family_q,family_a,release=app.foundation.release,
                                      scope=family_scope,nlp=app.knowledge_graph.semantic_parser())
                assert initial['status']=='unresolved_contextual_role' and not initial['proof_verified'],initial
                _,family_hop=run_semantic_hops(app,family_q,family_a,family_seed,{},initial,allowed=family_scope,
                                               expand=_with_graph_paragraphs)
                assert family_hop['verified_candidate'] and family_hop['proof']['decision']=='yes',family_hop
                assert family_hop['rounds'][0]['task']['kind']=='contextual_role_binding',family_hop
                receipt['contextual_logic_binding_control']=dict(standalone=family,initial=initial,hop=family_hop)
                save()
                print('SUN_CONTEXTUAL_LOGIC_BINDING_CONTROL='+json.dumps(dict(typed_role=True,
                    ground_identity_rejected=True,hop_verified=True,wisdom=True)),flush=True)
            # New modal atom proof: authored exact source, no benchmark labels.
            if os.getenv('CPU_LLM_COMPOSITIONAL_COMPILER')=='1':
                from cpu_llm.logical_compiler import source_compilation,compile_atom
                from cpu_llm.logical_binding import bind_compiled
                from cpu_llm.reasoning.registry import get,available
                modal_text='The applicant will have to support the proposal.'
                modal_id='sun-modal-proof-p0001'
                modal_rows=[dict(document_id=modal_id,chunk_text=modal_text)]
                modal_graph=[dict(document_id=modal_id,source_sha256=sha256(modal_text.encode()).hexdigest(),
                                  logical_compilation=source_compilation(modal_text,nlp))]
                modal_query='Will the applicant need to support the proposal?'
                proof=bind_compiled(modal_rows,modal_graph,modal_query,'',release=app.foundation.release,scope={modal_id},nlp=nlp)
                assert proof['proof_verified'] and proof['decision']=='yes',proof
                # Possibility of necessity cannot imply future necessity.
                other=bind_compiled(modal_rows,modal_graph,'Does the applicant have to support the proposal?','',
                                    release=app.foundation.release,scope={modal_id},nlp=nlp)
                assert not other['proof_verified'],other
                direction_text='The sender will have to send the parcel from France to Spain.'
                direction_id='sun-direction-proof-p0001'
                direction_rows=[dict(document_id=direction_id,chunk_text=direction_text)]
                direction_graph=[dict(document_id=direction_id,source_sha256=sha256(direction_text.encode()).hexdigest(),
                                      logical_compilation=source_compilation(direction_text,nlp))]
                direction_query='Will the sender need to send the parcel from France to Spain?'
                direction=bind_compiled(direction_rows,direction_graph,direction_query,'',release=app.foundation.release,scope={direction_id},nlp=nlp)
                if direction['proof_verified']:
                    assert direction['decision']=='yes',direction
                else:
                    # The pinned parser attaches the route to the nominal
                    # object. Do not repair an ambiguous dependency by fiat.
                    rejection=direction['logical_compiler']['goal_diagnostic']
                    assert rejection.get('argument',{}).get('reason')=='object:noun_phrase_unsupported_dependents',direction
                reversed_direction=bind_compiled(direction_rows,direction_graph,'Will the sender need to send the parcel from Spain to France?','',release=app.foundation.release,scope={direction_id},nlp=nlp)
                assert not reversed_direction['proof_verified'],reversed_direction
                assert compile_atom('Will she need to send the parcel from France to Spain?',nlp,question=True,request=True) is None
                print('SUN_DIRECTION_CONTROL='+json.dumps(dict(proof=direction['proof_verified'],reversed=reversed_direction['proof_verified'])),flush=True)
                if os.getenv('CPU_LLM_LEXICAL_BINDING')=='1':
                    lexical_text='The applicant will have to repay the loan.'
                    lexical_id='sun-lexical-proof-p0001'
                    lexical_rows=[dict(document_id=lexical_id,chunk_text=lexical_text)]
                    lexical_graph=[dict(document_id=lexical_id,source_sha256=sha256(lexical_text.encode()).hexdigest(),logical_compilation=source_compilation(lexical_text,nlp))]
                    lexical_query='Will the applicant need to pay the loan back?'
                    lexical=bind_compiled(lexical_rows,lexical_graph,lexical_query,'',release=app.foundation.release,scope={lexical_id},nlp=nlp)
                    assert lexical['proof_verified'] and lexical['decision']=='yes',lexical
                    assert not bind_compiled(lexical_rows,lexical_graph,'Will the applicant need to pay the person back?','',release=app.foundation.release,scope={lexical_id},nlp=nlp)['proof_verified']
                    receipt['lexical_control']=lexical
                    print('SUN_LEXICAL_CONTROL='+json.dumps(dict(proof=lexical['proof_verified'],goal=lexical['goal'])),flush=True)
                # Actual existing nodes get authored, explicit typed test inputs;
                # no such world/interval facts are fabricated for raw questions.
                modal=get('modal').decide(worlds_truth={'w1':True,'w2':False},accessible=['w1','w2']).public()
                temporal=get('temporal').decide(interval_a=(0,1),interval_b=(2,3)).public()
                assert modal['detail']['possible'] and not modal['detail']['necessary'],modal
                assert temporal['detail']['relation']=='before',temporal
                receipt['compositional_control']=dict(proof=proof,distinct_mode=other,
                    registry=available(),modal=modal,temporal=temporal,direction=direction,reversed_direction=reversed_direction)
                save()
                print('SUN_COMPOSITIONAL_CONTROL='+json.dumps(dict(proof=proof['proof_verified'],distinct_mode=other['proof_verified'],nodes=len(available()))),flush=True)
            # Held-out multi-chunk control. Start from exactly one authorized
            # goal rule, then use an explicit rule premise as a retrieval target.
            # The fixture selects only the starting chunk, never the conclusion.
            from cpu_llm.semantic_hops import run_semantic_hops
            from cpu_llm.logical_compiler import compile_prompt, instantiate
            from cpu_llm.pipeline import _with_graph_paragraphs
            hop_scope={'sun-hop-control-p'}
            hop_question='Am I permitted to appeal the decision?'
            hop_scenario='I am an applicant. I hold the credential.'
            nlp=app.knowledge_graph.semantic_parser()
            compiled=compile_prompt(hop_question,hop_scenario,nlp)
            assert compiled['goal'] and not compiled['blocked'],compiled
            seed=[r for r in app.index.search_allowed('appeal decision',hop_scope,top_k=4,as_of=None)
                  if r['document_id']=='sun-hop-control-p0001']
            assert len(seed)==1,seed
            graph=app.knowledge_graph.semantic_for_documents(seed,allowed=hop_scope)[0]
            rules=[g for r in graph['logical_compilation']['rules']
                   for g in instantiate(r['rule'],{compiled['goal'][0]}) if g['head']==compiled['goal']]
            assert rules,rules
            initial=dict(status='unresolved',goal=compiled['goal'],assumptions=compiled['assumptions'],
                         candidate_obligations=rules)
            expanded,hop=run_semantic_hops(app,hop_question,hop_scenario,seed,{},initial,
                                          allowed=hop_scope,expand=_with_graph_paragraphs)
            receipt['hop_control']=hop
            save()
            print('SUN_HOP_CONTROL='+json.dumps(dict(status=hop['status'],verified=hop['verified_candidate'],
                  new_sources=len(hop['new_sources']),decision=(hop.get('proof') or {}).get('decision'))),flush=True)
            assert hop['verified_candidate'] and hop['proof']['decision']=='yes',hop
            assert {e['document_id'] for e in hop['proof']['evidence']}=={'sun-hop-control-p0001','sun-hop-control-p0002'},hop
            # Explicit directed causal chain: reuse the existing conceptual
            # causal node as an advisory path diagnostic (not a proof).
            from cpu_llm.semantic_query_graph import prompt_graph
            from cpu_llm.semantic_root_profile import build_root_profile
            cause_scope={'sun-cause-control-p'}
            cause_question='Does the impact cause the deformation?'
            cause_scenario='The impact happens during the test.'
            seed=[r for r in app.index.search_allowed('impact compression',cause_scope,top_k=4,as_of=None)
                  if r['document_id']=='sun-cause-control-p0001']
            assert len(seed)==1,seed
            cause_graph=prompt_graph(cause_question,cause_scenario,nlp)
            cause_root=build_root_profile(cause_graph,cause_question,cause_scenario,
                         app.knowledge_graph.semantic_for_documents(seed,allowed=cause_scope),seed,app.foundation,
                         allowed=cause_scope)
            _,cause=run_semantic_hops(app,cause_question,cause_scenario,seed,cause_root,{"status":"unresolved"},
                                      allowed=cause_scope,expand=_with_graph_paragraphs)
            receipt['causal_control']=cause
            save()
            causal=next((x for x in (cause.get('causal_panel') or {}).get('node_readings',[]) if x['node']=='causal'),{})
            print('SUN_CAUSAL_CONTROL='+json.dumps(dict(status=cause['status'],causal_status=causal.get('status'),
                  new_sources=len(cause['new_sources'])),default=str),flush=True)
            assert causal.get('status')=='applied' and not cause['verified_candidate'],cause
            if os.getenv('CPU_LLM_SEMANTIC_CHAIN')=='1':
                chains=cause.get('dynamic_chains',[])
                reviews=[r for c in chains for r in c.get('readings',[])]
                assert any(c.get('via') and len({p['evidence']['document_id'] for p in c['premises']})>=2
                           for chain in chains for c in chain.get('candidates',[])),chains
                assert any(r['candidate_id']!='goal' and any(n['node']=='causal' and n['status']=='applied' and n['value']==1.0
                           for n in r['panel']['nodes']) for r in reviews),chains
                print('SUN_DYNAMIC_CHAIN='+json.dumps(dict(rounds=len(chains),reviews=len(reviews),
                           candidates=sum(len(c.get('candidates',[])) for c in chains))),flush=True)
            if os.getenv('CPU_LLM_SEMANTIC_CHAIN')=='1':
                from cpu_llm.semantic_chain import run_dynamic_chain
                from cpu_llm.reasoning_recovery import dense_encoder
                from time import monotonic
                expansion_scope={'physics-sun-expansion-p','biology-sun-expansion-p'}
                expansion_rows,_=app.index.strict_source_rows(expansion_scope,max_rows=12)
                assert len(expansion_rows)==8,expansion_rows
                expansion=run_dynamic_chain(expansion_rows,cause_root,scope=expansion_scope,
                              store=app.foundation,deadline=monotonic()+10,encode=dense_encoder(app.index.pipeline))
                receipt['expansion_control']=expansion
                save()
                assert any(len(c['premises'])==4 and c['expansion_axis']=='vertical' for c in expansion['candidates']),expansion
                assert any(c['expansion_axis']=='horizontal_alternative' for c in expansion['candidates']),expansion
                assert any(c['expansion_axis']=='horizontal_competing' for c in expansion['candidates']),expansion
                assert any(m['namespaces']==['physics','biology'] for m in expansion['domain_mappings']),expansion
                assert any(m['status']=='applied' and m['node']=='analogical' for m in expansion['mapping_readings']),expansion
                assert all(c['promotion']=='blocked' for c in expansion['candidates']),expansion
                print('SUN_EXPANSION_CONTROL='+json.dumps(dict(candidates=len(expansion['candidates']),
                      axes=dict(Counter(c['expansion_axis'] for c in expansion['candidates'])),
                      analogical_reviews=len(expansion['mapping_readings']),
                      search_targets=[t['kind'] for t in expansion['search_targets']])),flush=True)
            for case in questions:
                caller = CallerContext.make(app.tenant_id,'sun-paired',frozenset({sources[case['url']]+'-p'}))
                msg = f'Context:\n{case["scenario"]}\nQuestions:\n{case["question"]}'
                row = pair(app, caller, msg, case['id'], archive.label(case))
                row['independent_provider'],shadow = independent_provider(app, caller, msg)
                write_diagnostic(case,row,shadow)
                print('SUN_INDEPENDENT='+json.dumps(dict(id=case['id'], **row['independent_provider']),default=str),flush=True)
                receipt['cases'].append({k:v for k,v in row.items() if k not in ('native_contract','native_route','native_sources')})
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
        native_gate_eligible=sum('eligible' in r['gate_trace'] for r in rows),
        native_gate_skipped=sum('eligible' not in r['gate_trace'] for r in rows),
        independent_provider_invocations=sum(r['independent_provider']['receipt_status']!='not_invoked' for r in rows),
        independent_provider_statuses=dict(Counter(r['independent_provider']['receipt_status'] for r in rows)),
        independent_goal_statuses=dict(Counter(str(r['independent_provider']['compiler_goal_status']) for r in rows)),
        independent_candidate_replays=sum(r['independent_provider']['candidate_replayed'] for r in rows),
        modal_candidate_cases=sum(bool(r['independent_provider']['modal_candidate_status']) for r in rows),
        modal_sense_hops=sum(r['independent_provider']['modal_sense_hops'] for r in rows),
        contextual_role_statuses=dict(Counter(str(r['independent_provider']['contextual_role_status']) for r in rows)),
        contextual_role_matches=sum(r['independent_provider']['contextual_role_matches'] for r in rows),
        wisdom_statuses=dict(Counter(str(r['independent_provider']['wisdom_status']) for r in rows)),
        wisdom_research_tasks=sum(r['independent_provider']['wisdom_research_tasks'] for r in rows),
        hop_statuses=dict(Counter(r['independent_provider']['hop_status'] for r in rows)),
        hop_cases_with_new_evidence=sum(r['independent_provider']['hop_new_sources']>0 for r in rows),
        hop_new_sources=sum(r['independent_provider']['hop_new_sources'] for r in rows),
        hop_verified=sum(r['independent_provider']['hop_verified'] for r in rows),
        root_profile_statuses=dict(Counter(str(r['independent_provider']['root_profile_status']) for r in rows)),
        root_coverage={key:sum(bool(r['independent_provider']['root_metrics'].get(key)) for r in rows)
                       for key in ('query_frames','goal_frames','goal_root_frames','query_root_frames','modal_frames','reference_frames','scope_frames','source_frames','root_alignments')})
    # Distinct observation axes: a shadow response is the original contract,
    # a null label is unscored/unresolved, and a candidate is not a promotion.
    def label_coverage(key):
        return dict(exact=sum(r[key]==r["expected"] for r in rows),
                    wrong=sum(r[key] is not None and r[key]!=r["expected"] for r in rows),
                    unlabeled=sum(r[key] is None for r in rows))
    receipt["raw_language_scoreboard"]=dict(protocol=receipt["protocol"],
        cases=len(rows),baseline=label_coverage("baseline_label"),
        shadow_response=label_coverage("node_label"),runtime_admissions=sum(bool(r["node_receipt"]) for r in rows),
        runtime_statuses=dict(Counter(r["baseline_status"] for r in rows)),
        native_gate_eligible=sum("eligible" in r["gate_trace"] for r in rows),
        native_gate_skipped=sum("eligible" not in r["gate_trace"] for r in rows),
        independent_provider_invoked=sum(r["independent_provider"]["receipt_status"]!="not_invoked" for r in rows),
        independent_compiled_goals=sum(r["independent_provider"]["compiler_goal_status"]=="compiled" for r in rows),
        independent_verified_candidates=sum(bool(r["independent_provider"]["candidate_replayed"]) for r in rows),
        historical_reviewed_accuracy_comparable=False)
    save()
    print("SUN_RAW_LANGUAGE_SCOREBOARD="+json.dumps(receipt["raw_language_scoreboard"]),flush=True)
    print('SUN_SUMMARY='+json.dumps(receipt['summary']),flush=True)
    diagnostic_summary=dict(cases=diagnostic_rows,first_blockers=dict(Counter(r['first_observed_blocker'] for r in diagnostic_rows)),
                           historical_misses=[r for r in diagnostic_rows if r['historical_miss']])
    (out/'stage-summary.json').write_text(json.dumps(diagnostic_summary,indent=2,default=str),encoding='utf-8')
    assert len(diagnostic_rows)==24 and sum(r['historical_miss'] for r in diagnostic_rows)==6
    if os.getenv('CPU_LLM_SUN_TRACE')=='1':
        assert all('verification' in r['stages'] for r in diagnostic_rows), 'missing stage telemetry'
    assert all(r['evidence_coverage']['initial_status'] in {'recalled','no_new_candidates'} for r in diagnostic_rows), 'missing/configuration error in initial resonance'
    assert all(status in {'recalled','no_new_candidates','guard_blocked','row_budget'} for r in diagnostic_rows for status in r['evidence_coverage']['hop_statuses']), 'missing/configuration error in hop resonance'
    assert all(r['evidence_coverage']['ledger_status'] in {'recalled','no_new_candidates','no_seed'} for r in diagnostic_rows), 'vector ledger not consulted'
    assert all(status in {'recalled','no_new_candidates','no_seed','guard_blocked','not_configured'} for r in diagnostic_rows for status in r['evidence_coverage']['ledger_hop_statuses']), 'hop ledger error'
    assert sum(r['evidence_coverage']['ledger_reads']>0 for r in diagnostic_rows)>2, 'ledger activation has not improved over prior two cases'
    assert all(r['language_plan']['status']=='interpreted_candidate' for r in diagnostic_rows), 'missing language plan'
    if os.getenv('CPU_LLM_COMPOSITIONAL_COMPILER')=='1':
        assert all(r['language_plan']['source_ir_rows']>0 for r in diagnostic_rows), 'missing ingestion compositional IR'
        print('SUN_COMPOSITIONAL_COVERAGE='+json.dumps({k:sum(r['language_plan'][k] for r in diagnostic_rows) for k in ('modal_stacks','source_ir_rows','source_modal_stacks','section_rows')}),flush=True)
    if os.getenv('CPU_LLM_KB_LEXICON')=='1':
        assert all(r['language_plan']['kb_lexicon_source_count']>0 for r in diagnostic_rows), 'missing persisted KB lexicon observations'
        print('SUN_KB_LEXICON_COVERAGE='+json.dumps({k:sum(r['language_plan'][k] for r in diagnostic_rows) for k in ('kb_lexicon_source_count','kb_lexicon_matches')}),flush=True)
    if os.getenv('CPU_LLM_SUN_BLUEPRINT')=='1':
        bm=[r['independent_provider']['blueprint_metrics'] for r in rows]
        assert all(bm), 'missing blueprint contract'
        assert sum(m.get('source_occurrences',0) for m in bm)>0, 'missing blueprint source observations'
        print('SUN_BLUEPRINT_SUMMARY='+json.dumps(dict(cases=len(bm),**{k:sum(m.get(k,0) for m in bm) for k in ('question','scenario','source_occurrences','alignments','targets')},
            hops=sum(r['independent_provider']['blueprint_hops'] for r in rows))),flush=True)
    print('SUN_LANGUAGE_SUMMARY='+json.dumps(dict(cases=len(diagnostic_rows),grammars=dict(Counter(r['language_plan']['grammar'] for r in diagnostic_rows)),
        compiled_leaves=sum(r['language_plan']['compiled_leaves'] for r in diagnostic_rows),
        phrase_masks=sum(r['language_plan']['phrase_masks'] for r in diagnostic_rows),
        references=sum(r['language_plan']['references'] for r in diagnostic_rows))),flush=True)
    print('SUN_LEDGER_READS='+json.dumps(dict(cases=sum(r['evidence_coverage']['ledger_reads']>0 for r in diagnostic_rows),calls=sum(r['evidence_coverage']['ledger_reads'] for r in diagnostic_rows))),flush=True)
    print('SUN_RESONANCE_COVERAGE='+json.dumps({key:sum(r['evidence_coverage'][key] for r in diagnostic_rows if r['historical_miss']) for key in ('total','base','after_initial_resonance','expanded','final','new_initial_resonance','new_hop_resonance')}),flush=True)
    print('SUN_TRACE_SUMMARY='+json.dumps(dict(cases=len(diagnostic_rows),first_blockers=diagnostic_summary['first_blockers'])),flush=True)
    assert len(rows)==24 and all(r['equal'] for r in rows) and receipt['control']['equal'], 'baseline regression'
    assert all(r['independent_provider']['root_profile_status']=='advisory_only' for r in rows), 'root projection unavailable'
    assert receipt['summary']['root_coverage']['query_frames'] > 0, 'root projection has no frames'
    assert all(r['independent_provider']['hop_status']!='unavailable' for r in rows), 'hop layer unavailable'
    assert all(r['independent_provider']['hop_searches']<=4 and r['independent_provider']['hop_new_sources']<=12 for r in rows), 'hop budget'


if __name__ == '__main__':
    main()


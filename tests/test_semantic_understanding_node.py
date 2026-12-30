"""Shadow specialist isolation; no model, database, external provider or benchmark labels."""
from copy import deepcopy
from hashlib import sha256
import os
from types import SimpleNamespace
import unittest
from unittest.mock import patch, Mock

from cpu_llm.access import CallerContext
from cpu_llm.semantic_understanding_node import attach_semantic_understanding, legacy_scenario_enabled, eligibility_rejection

MESSAGE = 'Context:\nI am an applicant. I hold the permit.\nQuestions:\nAm I permitted to appeal the decision?'
TEXT = 'If an applicant holds the permit, that applicant is permitted to appeal the decision.'
DOC = 'public-p0001'


class SemanticNodeTests(unittest.TestCase):
    def setUp(self):
        f=SimpleNamespace(release='seed:hash')
        self.app=SimpleNamespace(tenant_id='t',foundation=f,index=SimpleNamespace(foundation=f),
                                 knowledge_graph=SimpleNamespace(foundation=f),guard=SimpleNamespace(check=lambda _:SimpleNamespace(decision='allow')))
        self.context=CallerContext.make('t','reader',{'public-p'},request_id='req')
        self.baseline=dict(tenant_id='t',answer_status='partial',status='partial',answer=None,answer_evidence=[],
                           reply=dict(answer_status='partial',text='Original unresolved reply.'),audit_passed=False)
        ev=dict(document_id=DOC,quote=TEXT,start=0,end=len(TEXT),source_sha256=sha256(TEXT.encode()).hexdigest())
        self.candidate=dict(tenant_id='t',caller_id='reader',request_id='req',answer_status='derived_inference',status='derived_inference',
            passages=[dict(document_id=DOC,chunk_text=TEXT)],answer_evidence=[ev],
            condition_binding=dict(status='verified_under_assumptions',proof_verified=True,decision='yes',proof=[dict(source=ev)]),
            semantic_query_graph=dict(advisory_alignments=[dict(document_id=DOC)]),scenario_retrieval=dict(base_ids=[DOC]))
        self.provider=Mock(return_value=self.candidate)
        self.env=patch.dict(os.environ,{'CPU_LLM_SEMANTIC_NODE':'1','CPU_LLM_SEMANTIC_QUERY_GRAPH':'1','CPU_LLM_SCENARIO_EVIDENCE':'1'})
        self.env.start();self.addCleanup(self.env.stop)

    def run_node(self,baseline=None,options=None,context=None,message=MESSAGE,raw=None):
        return attach_semantic_understanding(self.app,raw or message,message,self.baseline if baseline is None else baseline,
            context=self.context if context is None else context,options=options or {},provider=self.provider)

    def test_flag_disabled_legacy_route_unchanged(self):
        with patch.dict(os.environ,{'CPU_LLM_SEMANTIC_NODE':'0'}):
            self.assertTrue(legacy_scenario_enabled())
            self.assertIs(self.run_node(),self.baseline)
        self.assertFalse(legacy_scenario_enabled());self.provider.assert_not_called()

    def test_eligibility_diagnostics_preserve_safety(self):
        for fields, reason in [
            ({'answer_status':'needs_clarification'}, 'protected_or_complete_status'),
            ({'needs_clarification':True}, 'clarification'),
            ({'answer_evidence':[{}]}, 'existing_answer_evidence'),
            ({'stop_reason':'budget_exhausted'}, 'budget_or_cancel'),
            ({'request_plan':{'status':'multi'}}, 'compound_or_plan_limit'),
        ]:
            with self.subTest(reason=reason):
                baseline=dict(self.baseline, **fields)
                self.assertEqual(eligibility_rejection(baseline, {}), reason)
                self.assertIs(self.run_node(baseline), baseline)
        self.assertIsNone(eligibility_rejection(self.baseline, {}))
        self.assertEqual(eligibility_rejection(self.baseline, {'strict_evidence':True}), 'strict_evidence')
        self.assertIs(self.run_node(options={'strict_evidence':True}), self.baseline)
        self.provider.assert_not_called()

    def test_attach_parses_original_prompt_after_pipeline_query_rewrite(self):
        # The app pipeline may reduce "Context: ... Questions: ..." to a
        # retrieval-only question. The SUN hook must parse the original prompt.
        rewritten = "Am I permitted to appeal the decision?"
        result = attach_semantic_understanding(
            self.app, MESSAGE, rewritten, self.baseline,
            context=self.context, options={}, provider=self.provider
        )
        self.assertEqual(result["semantic_understanding"]["status"], "candidate_ready")
        self.provider.assert_called_once()

    def test_candidate_replay_never_promoted_and_deeply_separate(self):
        baseline=deepcopy(self.baseline);candidate=deepcopy(self.candidate)
        result=self.run_node();self.provider.assert_called_once()
        receipt=result.pop('semantic_understanding');self.assertEqual(result,baseline)
        self.assertEqual(self.baseline,baseline);self.assertEqual(self.candidate,candidate)
        self.assertEqual(receipt['status'],'candidate_ready')
        self.assertTrue(receipt['verifier_replayed_candidate']);self.assertEqual(receipt['candidate_decision'],'yes')
        self.assertEqual(receipt['foundation_release'],'seed:hash')
        self.assertFalse(receipt['index_write']);self.assertEqual(receipt['promotion'],'blocked')
        receipt['trace']['condition_binding']['decision']='no';self.assertEqual(self.candidate,candidate)

    def test_protected_statuses_and_existing_evidence_never_call(self):
        for status in ('answered','derived_inference','evidence_quote','blocked','unavailable','conflicting','contradicted','needs_clarification','conversation','computed'):
            with self.subTest(status=status):
                b=dict(self.baseline,answer_status=status);self.assertIs(self.run_node(b),b)
        for field in (dict(answer_evidence=[{}]),dict(needs_clarification=True),dict(task_results=[]),
                      dict(condition_binding={'proof_verified':True}),dict(guard_decision='block'),
                      dict(stop_reason='budget_exhausted'),dict(request_plan={'status':'multi'}),dict(semantic_understanding={})):
            with self.subTest(field=field):
                b=dict(self.baseline,**field);self.assertIs(self.run_node(b),b)
        self.provider.assert_not_called()

    def test_session_historical_specialist_and_non_scenario_skip(self):
        for opts in (dict(session_id='s'),dict(as_of=0),dict(math=True),dict(payment={'x':1}),dict(realization='model01')):
            self.assertIs(self.run_node(options=opts),self.baseline)
        self.assertIs(self.run_node(message='What color is a cedar?'),self.baseline)
        self.provider.assert_not_called()

    def test_denied_and_empty_or_wrong_tenant_do_not_retrieve(self):
        for ctx in (CallerContext.make('t','reader',set()),CallerContext.make('wrong','reader',{'public-p'})):
            self.assertIs(self.run_node(context=ctx),self.baseline)
        self.app.guard.check=lambda s: SimpleNamespace(decision='deny' if s=='raw blocked' else 'allow')
        self.assertIs(self.run_node(raw='raw blocked'),self.baseline)
        self.provider.assert_not_called()

    def test_scope_and_integrity_fail_closed(self):
        for mutation in ('foreign_row','foreign_trace','foreign_base','foreign_root','wrong_tenant','wrong_request','bad_hash','bad_span','duplicate_version'):
            with self.subTest(mutation=mutation):
                c=deepcopy(self.candidate)
                if mutation=='foreign_row':c['passages'].append(dict(document_id='secret-p0001',chunk_text='private'))
                elif mutation=='foreign_trace':c['semantic_query_graph']['advisory_alignments'].append(dict(document_id='secret-p0001'))
                elif mutation=='foreign_base':c['scenario_retrieval']['base_ids'].append('secret-p0001')
                elif mutation=='foreign_root':c['semantic_root_profile']=dict(root_alignments=[dict(document_id='secret-p0001')])
                elif mutation=='wrong_tenant':c['tenant_id']='other'
                elif mutation=='wrong_request':c['request_id']='other'
                elif mutation=='bad_hash':c['answer_evidence'][0]['source_sha256']='bad'
                elif mutation=='bad_span':c['answer_evidence'][0]['end']=1
                else:c['passages'].append(dict(document_id=DOC,chunk_text='altered'))
                self.provider.return_value=c
                r=self.run_node();rec=r.pop('semantic_understanding');self.assertEqual(r,self.baseline)
                self.assertEqual(rec['status'],'invalid_candidate');self.assertNotIn('trace',rec)

    def test_provider_failure_and_missing_configuration(self):
        self.provider.side_effect=RuntimeError('sensitive backend details')
        r=self.run_node();rec=r.pop('semantic_understanding');self.assertEqual(r,self.baseline)
        self.assertEqual(rec['error_kind'],'RuntimeError');self.assertNotIn('sensitive',str(rec))
        self.provider.reset_mock();self.app.foundation=None
        r=self.run_node();self.assertEqual(r['semantic_understanding']['status'],'not_configured');self.provider.assert_not_called()

    def test_unverified_candidates_remain_visible_not_verified(self):
        c=deepcopy(self.candidate);c['answer_status']='partial';c['status']='partial';c['answer_evidence']=[]
        c['condition_binding']=dict(status='unresolved',proof_verified=False,decision=None)
        self.provider.return_value=c
        r=self.run_node()['semantic_understanding'];self.assertEqual(r['status'],'candidate_ready')
        self.assertFalse(r['verifier_replayed_candidate']);self.assertIsNone(r['candidate_decision'])


    def test_domain_mapping_span_and_promotion_boundary(self):
        c=deepcopy(self.candidate)
        a=dict(c['answer_evidence'][0]);a['chunk_sha256']=a.pop('source_sha256')
        mapping=dict(mapping_id='sun-map-0',promotion='blocked',index_write=False,
                     claim_status='UNVERIFIED_HYPOTHESIS',reasoning_admission=False,
                     premises=[dict(evidence=a),dict(evidence=deepcopy(a))])
        c['semantic_hops']=dict(promotion='blocked',index_write=False,
              dynamic_chains=[dict(promotion='blocked',index_write=False,domain_mappings=[mapping])])
        self.provider.return_value=c
        self.assertEqual(self.run_node()['semantic_understanding']['status'],'candidate_ready')
        for field,value in [('promotion','approved'),('reasoning_admission',True),('index_write',True)]:
            bad=deepcopy(c);bad['semantic_hops']['dynamic_chains'][0]['domain_mappings'][0][field]=value
            self.provider.return_value=bad
            self.assertEqual(self.run_node()['semantic_understanding']['status'],'invalid_candidate')
        bad=deepcopy(c);bad['semantic_hops']['dynamic_chains'][0]['domain_mappings'][0]['premises'][0]['evidence']['chunk_sha256']='bad'
        self.provider.return_value=bad
        self.assertEqual(self.run_node()['semantic_understanding']['status'],'invalid_candidate')


    def test_stage_diagnostic_source_hash_boundary(self):
        c=deepcopy(self.candidate)
        ref=dict(document_id=DOC,source_sha256=sha256(TEXT.encode()).hexdigest())
        c['semantic_diagnostics']=dict(promotion='blocked',index_write=False,events=[dict(stage='retrieval',sources=[ref])])
        self.provider.return_value=c
        self.assertEqual(self.run_node()['semantic_understanding']['status'],'candidate_ready')
        ref['source_sha256']='tampered'
        self.assertEqual(self.run_node()['semantic_understanding']['status'],'invalid_candidate')


if __name__=='__main__':unittest.main()


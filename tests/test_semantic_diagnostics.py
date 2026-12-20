import unittest
from cpu_llm.semantic_diagnostics import SemanticDiagnostics,row_refs,MAX_EVENTS
from cpu_llm.semantic_chain import _goal

class SemanticDiagnosticTests(unittest.TestCase):
    def test_scope_and_no_raw_text(self):
        rows=[dict(document_id='public-p0001',chunk_text='public text'),dict(document_id='private-p0001',chunk_text='secret text')]
        refs=row_refs(rows,{'public-p'})
        self.assertEqual(len(refs),1)
        self.assertEqual(set(refs[0]),{'document_id','source_sha256'})
        self.assertNotIn('public text',str(refs))
        self.assertNotIn('private',str(refs))
    def test_bounded_ordered_events(self):
        d=SemanticDiagnostics()
        for n in range(MAX_EVENTS+2):d.emit('test',count=n)
        r=d.public();self.assertEqual(len(r['events']),MAX_EVENTS);self.assertEqual(r['omitted_events'],2)
        self.assertEqual([e['sequence'] for e in r['events']],list(range(MAX_EVENTS)))
        self.assertEqual(r['promotion'],'blocked');self.assertFalse(r['index_write'])
    def test_actual_goal_skip_reason(self):
        reasons={}
        self.assertIsNone(_goal({'query_frames':[dict(origin='query_goal',modal_candidates=['can'])]},reasons))
        self.assertEqual(reasons,{'unresolved_modality_or_scope':1})

class DeepTraceTests(unittest.TestCase):
    def test_scoped_word_and_rank_trace(self):
        from cpu_llm.sun_deep_trace import DeepTrace,digest
        d=DeepTrace({'public-p'},raw_words=True)
        d.retrieval('base_search','Glass hit glass?',[
            dict(document_id='private-p0001',chunk_text='secret'),
            dict(document_id='public-p0001',chunk_text='glass breaks',final_score=0.8)])
        e=d.events[0]
        self.assertEqual([w['word'] for w in e['words']],['glass','hit','glass'])
        self.assertEqual([w['lexical_overlap_ranks'] for w in e['words']],[[1],[],[1]])
        self.assertEqual(e['sources'][0]['document_sha256'],digest('public-p0001'))
        self.assertNotIn('secret',str(d.public()))
        self.assertNotIn(digest('private-p0001'),str(d.public()))
        safe=DeepTrace(None);safe.retrieval('base_search','secret',[])
        self.assertNotIn('secret',str(safe.public()))
    def test_node_call_exactly_once_and_context_reset(self):
        from unittest.mock import patch
        from types import SimpleNamespace
        from cpu_llm.sun_deep_trace import active,traced_scenario,wrap_node
        import os
        observed=[]
        class Node:
            name='test'
            def decide(self,**kw):
                observed.append(kw);return SimpleNamespace(value=1.,detail={'reason':'private text'})
            def embed(self):return None
        @traced_scenario
        def run(app,original,plan,context,options):
            self.assertIsNotNone(active())
            wrap_node(Node()).decide(goal='private goal')
            return {'answer_status':'partial'}
        with patch.dict(os.environ,{'CPU_LLM_SEMANTIC_NODE':'1','CPU_LLM_SUN_DEEP_TRACE':'1'}):
            result=run(None,'',{},None,{})
        self.assertIsNone(active());self.assertEqual(len(observed),1)
        trace=result['semantic_diagnostics']['deep_trace'];events=trace['events']
        self.assertEqual([e['stage'] for e in events],['node_call','node_result','response_gate'])
        self.assertEqual(events[0]['call_id'],events[1]['call_id'])
        self.assertNotIn('private goal',str(trace));self.assertNotIn('private text',str(trace))
    def test_trace_off_and_exception_reset(self):
        from unittest.mock import patch
        from cpu_llm.sun_deep_trace import active,traced_scenario
        import os
        @traced_scenario
        def run(app,original,plan,context,options):
            if active():raise ValueError('failure')
            return {'answer_status':'partial'}
        with patch.dict(os.environ,{'CPU_LLM_SEMANTIC_NODE':'1','CPU_LLM_SUN_DEEP_TRACE':'0'}):
            self.assertNotIn('semantic_diagnostics',run(None,'',{},None,{}))
        with patch.dict(os.environ,{'CPU_LLM_SEMANTIC_NODE':'1','CPU_LLM_SUN_DEEP_TRACE':'1'}):
            with self.assertRaises(ValueError):run(None,'',{},None,{})
        self.assertIsNone(active())

    def test_scenario_route_preserved_with_trace_on_and_off(self):
        """Exercise real execute_scenario, not merely its trace decorator.

        Stub storage/graph boundaries only: enhanced encoding, authorized
        retrieval, fusion, final stage receipt, and trace cleanup all run.
        """
        import os,sys
        from types import SimpleNamespace
        from unittest.mock import patch,Mock
        from cpu_llm.scenario_context import execute_scenario
        from cpu_llm.sun_deep_trace import active,digest
        from cpu_llm.access import CallerContext
        rows=[dict(document_id='public-p0001',chunk_text='The glass window breaks.'),
              dict(document_id='private-p0001',chunk_text='private material')]
        index=SimpleNamespace(encode_query=Mock(return_value='tensor'),
                              search_allowed=Mock(return_value=rows),
                              intent_for=Mock(return_value={}))
        app=SimpleNamespace(tenant_id='test',index=index,knowledge_graph=None)
        context=CallerContext.make('test','reader',{'public-p'},request_id='scenario-test')
        plan=dict(question='Does the glass window break?',scenario='I hit the glass window yesterday.')
        pipeline=SimpleNamespace(_with_graph_paragraphs=lambda app,q,rows,**kw:rows)
        foundation=SimpleNamespace(relation_context=lambda *a,**kw:{})
        graph=SimpleNamespace(prompt_graph=lambda *a,**kw:dict(status='unresolved',frames=[]),align_candidates=lambda *a:[])
        env=dict(CPU_LLM_SEMANTIC_QUERY_GRAPH='1',CPU_LLM_CONDITION_BINDING='0',CPU_LLM_SEMANTIC_HOPS='0',CPU_LLM_COMPOSITIONAL_COMPILER='0',CPU_LLM_SUN_TRACE='1',CPU_LLM_SUN_TRACE_WORDS='0')
        with patch.dict(sys.modules,{'cpu_llm.pipeline':pipeline,'cpu_llm.semantic_foundation':foundation,'cpu_llm.semantic_query_graph':graph}),patch.dict(os.environ,env):
            with patch.dict(os.environ,{'CPU_LLM_SEMANTIC_NODE':'0','CPU_LLM_SUN_DEEP_TRACE':'0'}):
                legacy=execute_scenario(app,'question',plan,context,{})
            with patch.dict(os.environ,{'CPU_LLM_SEMANTIC_NODE':'1','CPU_LLM_SUN_DEEP_TRACE':'0'}):
                off=execute_scenario(app,'question',plan,context,{})
            with patch.dict(os.environ,{'CPU_LLM_SEMANTIC_NODE':'1','CPU_LLM_SUN_DEEP_TRACE':'1'}):
                on=execute_scenario(app,'question',plan,context,{})
        for field in ('answer_status','answer','reply','passages','answer_evidence'):
            self.assertEqual(legacy[field],off[field]);self.assertEqual(off[field],on[field])
        self.assertNotIn('semantic_diagnostics',legacy)
        self.assertNotIn('deep_trace',off['semantic_diagnostics'])
        deep=on['semantic_diagnostics']['deep_trace'];events=deep['events']
        stages=[e['stage'] for e in events]
        self.assertEqual(stages.count('encode_query'),2)
        self.assertEqual(stages.count('base_search'),2)
        self.assertIn('verification',[e['stage'] for e in on['semantic_diagnostics']['events']])
        self.assertEqual(stages[-1],'response_gate')
        self.assertNotIn(digest('private-p0001'),str(deep))
        self.assertEqual(index.search_allowed.call_count,6)
        self.assertIsNone(active())

class RelationTraceTests(unittest.TestCase):
    def test_source_clause_sidecar_does_not_change_compiler_and_is_scoped(self):
        import os
        from unittest.mock import patch
        from cpu_llm.semantic_query_graph import source_graph
        from cpu_llm.sun_deep_trace import DeepTrace,_ACTIVE,trace_source_clauses,digest
        from cpu_llm.logical_compiler import source_compilation
        text="Every applicant who is registered is eligible. Can my mother claim back VAT?"
        with patch.dict(os.environ,{"CPU_LLM_LOGICAL_COMPILER":"1","CPU_LLM_SUN_RELATION_TRACE":"1"}):
            g=source_graph(text)
            self.assertEqual(g["logical_compilation"],source_compilation(text))
            self.assertTrue(g["logical_clause_observations"]["clauses"])
            d=DeepTrace({"public-p"})
            token=_ACTIVE.set(d)
            try:
                rows=[dict(document_id="public-p0001",chunk_text=text),dict(document_id="private-p0001",chunk_text=text)]
                graphs=[dict(g,document_id=r["document_id"]) for r in rows]
                trace_source_clauses(rows,graphs,"initial")
                trace_source_clauses(rows,graphs,"hop")
            finally:_ACTIVE.reset(token)
        self.assertEqual(len(d.events),1)
        e=d.events[0]
        self.assertEqual(e["invalid_spans"],0)
        self.assertEqual(e["document_sha256"],digest("public-p0001"))
        self.assertNotIn(digest("private-p0001"),str(d.public()))
        self.assertNotIn("my mother",str(d.public()))
        self.assertTrue(any(r["status"]=="blocked" for r in e["clauses"]))

    def test_compiler_blocked_trace_has_exact_reason_without_new_proof(self):
        import os
        from unittest.mock import patch
        from cpu_llm.logical_binding import bind_compiled
        from cpu_llm.sun_deep_trace import DeepTrace,_ACTIVE
        question="Can my mother claim back VAT?"
        d=DeepTrace(set())
        with patch.dict(os.environ,{"CPU_LLM_SUN_RELATION_TRACE":"1"}):
            token=_ACTIVE.set(d)
            try:
                r=bind_compiled([],[],question,"She is my mother.",release="test",scope=set())
            finally:_ACTIVE.reset(token)
        self.assertFalse(r["proof_verified"])
        stages=[e["stage"] for e in d.events]
        self.assertIn("compiler_goal_attempt",stages)
        self.assertIn("compiler_scenario_clause",stages)
        gate=d.events[-1]
        self.assertEqual(gate["reason"],"goal_uncompiled")
        self.assertEqual(gate["node_verification"],"not_invoked")
        self.assertNotIn(question,str(d.public()))

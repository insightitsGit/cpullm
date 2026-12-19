"""Dynamic SUN chaining: actual existing synthesis and conceptual nodes."""
import unittest
from time import monotonic
from unittest.mock import patch
from types import SimpleNamespace
from cpu_llm.foundation_store import bundled_foundation
from cpu_llm.semantic_chain import run_dynamic_chain
from cpu_llm.semantic_hops import run_semantic_hops


def row(n,text,source='public'):
    return dict(document_id=f'{source}-p{n:04d}',chunk_text=text)


def root():
    return {'query_frames':[dict(origin='query_goal',root_predicate_candidates=['causes'],
              roles=[dict(role='nsubj',text='impact'),dict(role='dobj',text='deformation')])]}


class ChainTests(unittest.TestCase):
    def setUp(self):
        self.store=bundled_foundation()
        self.left=row(1,'The impact causes the compression.')
        self.right=row(2,'The compression causes the deformation.')

    def run_chain(self,rows,profile=None):
        return run_dynamic_chain(rows,profile or root(),scope={'public-p'},store=self.store,deadline=monotonic()+10)

    def test_nodes_follow_composition_and_link_sources(self):
        result=self.run_chain([self.left,self.right])
        self.assertEqual(result['status'],'completed')
        chain=next(c for c in result['candidates'] if c['operator']=='recombination')
        self.assertEqual(chain['via'],['the compression'])
        self.assertEqual({p['evidence']['document_id'] for p in chain['premises']},{'public-p0001','public-p0002'})
        self.assertTrue(all(p['evidence']['chunk_sha256'] for p in chain['premises']))
        reading=next(r for r in result['readings'] if r['candidate_id']==chain['candidate_id'])
        self.assertEqual(next(n['value'] for n in reading['panel']['nodes'] if n['node']=='causal'),1.0)
        self.assertTrue(all(t['parent_id']=='sun.compose' for t in result['tasks'][1:]))
        self.assertEqual(chain['promotion'],'blocked')
        self.assertEqual(result['search_targets'],[])
        self.assertEqual(result,self.run_chain([self.left,self.right]))

    def test_missing_link_drives_hop(self):
        seed=row(0,'The impact occurs.')
        profile=root(); profile['query_frames'][0]['concept_candidates']=[{'id':'impact'}]
        queries=[]
        def search(q,scope,top_k,as_of):
            queries.append(q)
            if q=='the compression causes deformation':
                return [self.right,row(9,'private','private')]
            return [self.left]
        app=SimpleNamespace(foundation=self.store,index=SimpleNamespace(search_allowed=search,intent_for=lambda q:{}),
              knowledge_graph=SimpleNamespace(semantic_for_documents=lambda *a,**kw:[]),
              guard=SimpleNamespace(check=lambda q:SimpleNamespace(decision='allow')))
        with patch.dict('os.environ',{'CPU_LLM_SEMANTIC_CHAIN':'1'}):
            rows,rec=run_semantic_hops(app,'Does impact cause deformation?','The impact occurs.',[seed],profile,{},
                            allowed={'public-p'},expand=lambda app,q,rows,**kw:rows)
        self.assertEqual(queries[2],'the compression causes deformation')
        self.assertEqual(rows,[seed,self.left,self.right])
        self.assertFalse(rec['verified_candidate'])
        self.assertEqual(rec['dynamic_chains'][0]['search_targets'][0]['kind'],'node_missing_link')
        self.assertEqual(rec['rounds'][2]['task']['kind'],'node_missing_link')
        self.assertLessEqual(len(queries),4)

    def test_scope_and_qualified_edges(self):
        result=self.run_chain([self.left,row(9,'The compression causes the deformation.','private')])
        self.assertEqual(result['status'],'invalid_scope')
        result=self.run_chain([self.left,row(2,'The compression may cause the deformation.')])
        self.assertFalse(any(c['via'] for c in result['candidates']))
        self.assertTrue(all(r['panel']['promotion']=='blocked' for r in result['readings']))

    def test_reverse_edge_does_not_make_chain(self):
        result=self.run_chain([self.left,row(2,'The deformation causes the compression.')])
        self.assertFalse(any(c['via'] for c in result['candidates']))

    def test_vertical_horizontal_breadth_and_candidate_specific_review(self):
        rows=[self.left,row(2,'The compression causes the stress.'),row(3,'The stress causes the strain.'),
              row(4,'The strain causes the deformation.'),row(5,'The impact causes the heating.'),
              row(6,'The heating causes the deformation.'),row(7,'The corrosion causes the deformation.'),
              row(8,'The strain causes the impact.')] # cycle must never appear
        result=self.run_chain(rows)
        four=next(c for c in result['candidates'] if len(c['premises'])==4)
        self.assertEqual(four['via'],['the compression','the stress','the strain'])
        self.assertEqual(four['expansion_axis'],'vertical')
        alt=next(c for c in result['candidates'] if c['expansion_axis']=='horizontal_alternative')
        self.assertEqual(alt['via'],['the heating'])
        rival=next(c for c in result['candidates'] if c['expansion_axis']=='horizontal_competing')
        self.assertEqual(rival['subjects'],['The corrosion'])
        self.assertEqual(rival['operator'],'competing_explanation')
        self.assertTrue(any(t['kind']=='node_competing_link' for t in result['search_targets']))
        self.assertTrue(all(c['promotion']=='blocked' and len(c['premises'])<=4 for c in result['candidates']))
        self.assertEqual(result,self.run_chain(rows))
        for c in (four,alt,rival):
            reading=next(r for r in result['readings'] if r['candidate_id']==c['candidate_id'])
            self.assertEqual(next(n['value'] for n in reading['panel']['nodes'] if n['node']=='causal'),1.0)

    def test_cross_namespace_analogy_reuses_node_with_role_order(self):
        rows=[row(1,'The impact causes the compression.','physics'),
              row(1,'The stimulus causes the response.','biology'),
              row(2,'The stimulus has the response.','biology'),
              row(3,'The stimulus may cause the outcome.','biology')]
        calls=[]
        def encode(values):
            calls.append(values)
            return [[0,0],[1,1],[1,0],[2,1]]
        def run(encoder,scope={'physics-p','biology-p'}):
            return run_dynamic_chain(rows,root(),scope=scope,store=self.store,deadline=monotonic()+10,encode=encoder)
        result=run(encode)
        self.assertEqual(len(result['domain_mappings']),1)
        m=result['domain_mappings'][0]
        self.assertEqual(m['namespaces'],['physics','biology'])
        self.assertEqual(m['roles'],['event','state_change'])
        self.assertEqual(calls,[['The impact','the compression','The stimulus','the response']])
        self.assertEqual(result['mapping_readings'][0]['node'],'analogical')
        self.assertEqual(result['mapping_readings'][0]['value'],1.0)
        self.assertTrue(any(t['kind']=='node_domain_continuation' for t in result['search_targets']))
        self.assertFalse(m['reasoning_admission'])
        self.assertEqual(run(None)['mapping_readings'][0]['status'],'needs_input')
        self.assertEqual(run(lambda _: [[1,1]]*4)['mapping_readings'][0]['status'],'needs_input')
        self.assertEqual(run(encode,{'physics-p'})['status'],'invalid_scope')
        self.assertTrue(all(p['evidence']['chunk_sha256'] for p in m['premises']))

    def test_same_namespace_and_conflicting_revisions_are_not_mapped(self):
        rows=[row(1,'The impact causes the compression.','physics'),
              row(2,'The stimulus causes the response.','physics')]
        result=run_dynamic_chain(rows,root(),scope={'physics-p'},store=self.store,deadline=monotonic()+10)
        self.assertEqual(result['domain_mappings'],[])
        rows.append(row(2,'The stimulus causes the outcome.','physics'))
        result=run_dynamic_chain(rows,root(),scope={'physics-p'},store=self.store,deadline=monotonic()+10)
        self.assertEqual(result['status'],'conflicting_source_version')

    def test_equal_spelling_does_not_join_namespaces(self):
        rows=[row(1,'The impact causes the compression.','physics'),
              row(1,'The compression causes the deformation.','biology')]
        result=run_dynamic_chain(rows,root(),scope={'physics-p','biology-p'},store=self.store,deadline=monotonic()+10)
        self.assertFalse(any(c['via'] for c in result['candidates']))
        self.assertTrue(any(t['kind']=='node_missing_link' for t in result['search_targets']))
        self.assertEqual(result['domain_mappings'],[])

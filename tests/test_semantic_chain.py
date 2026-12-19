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

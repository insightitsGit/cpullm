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

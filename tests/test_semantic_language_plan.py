import unittest
from hashlib import sha256
from cpu_llm.semantic_language_plan import build_language_plan,replay_separable_goals
from cpu_llm.semantic_hops import run_semantic_hops
from cpu_llm.foundation_store import bundled_foundation
from types import SimpleNamespace
from unittest.mock import Mock


def dictionary(text):
    phrase="claim back"
    i=text.casefold().find(phrase)
    return dict(version="mock-v3",status="guarded",phrase_masks=[] if i<0 else [
        dict(id="claim-back",sense="seek a refund or recovery",text=text[i:i+len(phrase)],start=i,end=i+len(phrase))])


def plan(q,*,frames=(),stored=(),rows=(),compiler=lambda q:None):
    return build_language_plan(q,"",{"frames":frames},stored,rows,scope={"public-p"},
                               interpret=dictionary,compile_leaf=compiler)


class LanguagePlanTests(unittest.TestCase):
    def test_phrase_and_possessive_remain_candidates(self):
        q="Can my sister claim back the fee?"
        p=plan(q)
        self.assertEqual(p["references"][0]["relation"],"sister_of")
        self.assertEqual(p["lexicon"]["phrase_masks"][0]["id"],"claim-back")
        self.assertIn("seek a refund or recovery",p["search_targets"][0]["query"])
        self.assertFalse(p["reasoning_admission"])
        self.assertFalse(p["replayable"])
        self.assertIsNone(p["leaves"][0]["atom"])

    def test_conditional_never_asserts_condition(self):
        p=plan("Do I pay the fee if I cancel the order?",
               compiler=lambda q:("actor","pay","fee",False,"asserted"))
        self.assertEqual(p["grammar"],"conditional")
        self.assertEqual(p["condition"]["status"],"hypothetical_not_asserted")
        self.assertFalse(p["replayable"])
        self.assertFalse(p["leaves"][0]["reasoning_admission"])

    def test_explicit_conjunction_replays_independently_not_parent(self):
        p=plan("Is the applicant eligible and is the applicant registered?",
               compiler=lambda q:("applicant","has_state",q.split()[-1].strip("?"),False,"asserted"))
        self.assertTrue(p["replayable"])
        check=Mock(side_effect=[dict(status="verified_under_assumptions",proof_verified=True,decision="yes"),
                                dict(status="unresolved")])
        r=replay_separable_goals(p,[],[],"",release="v",scope={"public-p"},nlp=None,verify=check)
        self.assertEqual(check.call_count,2)
        self.assertTrue(r[0]["proof_verified"])
        self.assertFalse(r[1]["proof_verified"])
        self.assertTrue(all(x["promotion"]=="blocked" for x in r))

    def test_shared_auxiliary_is_not_copied(self):
        q="Can I file the application and request reimbursement?"
        frames=[dict(origin="query_goal",predicate_start=q.index("file"),predicate_end=q.index("file")+4,
                     predicate="file",representation="dependency_candidate",roles=[]),
                dict(origin="query_goal",predicate_start=q.index("request"),predicate_end=q.index("request")+7,
                     predicate="request",representation="dependency_candidate",roles=[])]
        p=plan(q,frames=frames,compiler=lambda q:self.fail("must not compile ambiguous fragments"))
        self.assertEqual(p["grammar"],"conjunction_candidate")
        self.assertEqual(len(p["leaves"]),2)
        self.assertFalse(p["replayable"])

    def test_discourse_reference_and_nonasserted_lead(self):
        q="I want to change the account. Is this allowed?"
        p=plan(q,compiler=lambda q:self.fail("unresolved discourse"))
        self.assertEqual(p["references"][0]["kind"],"discourse_event")
        self.assertTrue(p["context"])
        self.assertFalse(p["replayable"])

    def test_source_masks_exact_scope_and_hash(self):
        text="You can claim back the fee."
        rows=[dict(document_id="public-p0001",chunk_text=text),dict(document_id="private-p0001",chunk_text=text)]
        stored=[dict(document_id=r["document_id"],source_sha256=sha256(text.encode()).hexdigest()) for r in rows]
        stored.append(dict(document_id="public-p0001",source_sha256="wrong"))
        p=plan("Can I claim back the fee?",rows=rows,stored=stored)
        self.assertEqual([s["document_id"] for s in p["source_annotations"]],["public-p0001"])
        self.assertFalse(p["index_write"])

    def test_language_search_precedes_advisory_foundation(self):
        calls=[]
        app=SimpleNamespace(foundation=bundled_foundation(),index=SimpleNamespace(
            search_allowed=lambda q,*a,**kw:calls.append(q) or [],intent_for=lambda q:{}),
            guard=SimpleNamespace(check=lambda q:SimpleNamespace(decision="allow")),
            knowledge_graph=SimpleNamespace(semantic_for_documents=lambda *a,**kw:[]))
        q="Can I claim back the fee?"
        p=plan(q)
        root=dict(query_frames=[dict(concept_candidates=[dict(id="impact")])])
        run_semantic_hops(app,q,"",[],root,{},allowed={"public-p"},
                          expand=lambda app,q,rows,**kw:rows,language_plan=p)
        self.assertIn("seek a refund or recovery",calls[0])
        self.assertLessEqual(len(calls),4)

class KBLexiconTests(unittest.TestCase):
    @staticmethod
    def frame(text,origin):
        a=text.index('anneals');b=text.index('alloy')
        return dict(representation='dependency_candidate',origin=origin,predicate='anneal',predicate_start=a,predicate_end=a+7,text=text,start=0,end=len(text),roles=[dict(role='dobj',text='alloy',start=b,end=b+5)])

    def test_ingestion_source_graph_observes_new_domain_and_scoped_query(self):
        import os
        from unittest.mock import patch
        from cpu_llm.semantic_query_graph import source_graph
        from cpu_llm.kb_lexicon import lookup
        from hashlib import sha256
        text='The technician anneals the alloy.'
        question='Who anneals the alloy?'
        frame=self.frame(text,'source_candidate')
        with patch.dict(os.environ,{'CPU_LLM_KB_LEXICON':'1','CPU_LLM_LOGICAL_COMPILER':'0','CPU_LLM_COMPOSITIONAL_COMPILER':'0'}),patch('cpu_llm.semantic_query_graph._dependency_frames',return_value=[frame]):
            graph=dict(source_graph(text),document_id='public-p0001')
        self.assertIn('anneal',[a['lemma'] for a in graph['kb_lexicon']['actions']])
        self.assertFalse(graph['kb_lexicon']['reasoning_admission'])
        semantic={'frames':[self.frame(question,'query_goal')]}
        public=dict(document_id='public-p0001',chunk_text=text)
        private=dict(document_id='private-p0001',chunk_text=text)
        private_graph=dict(graph,document_id='private-p0001')
        result=lookup(question,'',semantic,[graph,private_graph],[public,private],scope={'public-p'})
        self.assertEqual([x['document_id'] for x in result['sources']],['public-p0001'])
        self.assertEqual(result['sources'][0]['actions'][0]['lemma'],'anneal')
        self.assertFalse(result['reasoning_admission'])
        with patch.dict(os.environ,{'CPU_LLM_KB_LEXICON':'1'}):
            interpreted=plan(question,frames=semantic['frames'],stored=[graph,private_graph],rows=[public,private])
        self.assertEqual(interpreted['kb_lexicon'],result)
        self.assertFalse(interpreted['reasoning_admission'])
        self.assertFalse(interpreted['replayable'])
        # Replacement or deleted source cannot continue to enrich the lexicon.
        self.assertEqual(lookup(question,'',semantic,[graph],[dict(public,chunk_text='Replaced.')],scope={'public-p'})['sources'],[])
        self.assertEqual(lookup(question,'',semantic,[graph],[],scope={'public-p'})['sources'],[])
        self.assertEqual(lookup(question,'',semantic,[graph],[public,dict(public,chunk_text='Conflicting.')],scope={'public-p'})['sources'],[])
        # Tampered sidecar cannot supply observations.
        bad=dict(graph,kb_lexicon=dict(graph['kb_lexicon'],terms=[]))
        self.assertEqual(lookup(question,'',semantic,[bad],[public],scope={'public-p'})['sources'],[])

    def test_no_parser_and_feature_default(self):
        import os
        from unittest.mock import patch
        from cpu_llm.semantic_query_graph import source_graph
        text='A microfluidic assay.'
        with patch.dict(os.environ,{'CPU_LLM_KB_LEXICON':'0'}):
            self.assertNotIn('kb_lexicon',source_graph(text))
        with patch.dict(os.environ,{'CPU_LLM_KB_LEXICON':'1'}):
            obs=source_graph(text)['kb_lexicon']
        self.assertIn('microfluidic',[x['key'] for x in obs['terms']])
        self.assertEqual(obs['actions'],[])
        self.assertFalse(obs['reasoning_admission'])


if __name__=="__main__":
    unittest.main()

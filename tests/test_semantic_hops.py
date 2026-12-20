"""Isolated logic-directed retrieval orchestration; no model or external DB."""
from hashlib import sha256
from types import SimpleNamespace
import unittest

from cpu_llm.foundation_store import bundled_foundation
from cpu_llm.semantic_hops import run_semantic_hops, _foundation_tasks


def row(n,text,source="public"):
    return dict(document_id=f"{source}-p{n:04d}",chunk_text=text)


def evidence(r):
    text=r["chunk_text"]
    return dict(document_id=r["document_id"],quote=text,start=0,end=len(text),
                source_sha256=sha256(text.encode()).hexdigest())


class HopTests(unittest.TestCase):
    def setUp(self):
        self.base=row(1,"The initial source.")
        self.mid=row(2,"The intermediate source.")
        self.end=row(3,"The final source.")
        self.calls=[]
        self.store=bundled_foundation()
        self.graph=SimpleNamespace(semantic_for_documents=lambda rows,allowed: [])
        def search(q,scope,top_k,as_of):
            self.calls.append((q,scope,top_k))
            return [self.mid] if len(self.calls)==1 else [self.end, row(4,"secret",source="private")]
        self.app=SimpleNamespace(foundation=self.store,index=SimpleNamespace(search_allowed=search,intent_for=lambda q:{}),
             knowledge_graph=self.graph,guard=SimpleNamespace(check=lambda q:SimpleNamespace(decision="allow")))
        self.root=dict(query_frames=[dict(origin="query_goal",concept_candidates=[dict(id="impact")],
                                         root_predicate_candidates=[],roles=[])])
        self.binding=dict(status="unresolved_source_language",goal=["person","has","permit",False,"asserted"],
             candidate_obligations=[dict(premises=[["person","has","credential",False,"asserted"]])])
        self.expand=lambda app,q,rows,**kw: rows

    def execute(self,verify,**kw):
        return run_semantic_hops(self.app,"Does the person have permission?","The person has a credential.",
               kw.get("rows",[self.base]),self.root,kw.get("binding",self.binding),
               allowed={"public-p"},expand=self.expand,verify=verify)

    def test_existing_verifier_drives_second_hop(self):
        verified=[]
        def check(rows,stored):
            verified.append([r["document_id"] for r in rows])
            if len(verified)==1:
                return dict(status="unresolved_source_language",candidate_obligations=[
                     dict(premises=[["person","has","approval",False,"asserted"]])])
            return dict(status="verified_under_assumptions",proof_verified=True,evidence=[evidence(self.end)])
        # Only the first search in round one finds a new row; round two's
        # first query must be the new logical premise.
        def search(q,scope,top_k,as_of):
            self.calls.append((q,scope,top_k))
            return [self.mid] if len(self.calls)<=2 else [self.end,row(4,"secret","private")]
        self.app.index.search_allowed=search
        rows,rec=self.execute(check)
        self.assertEqual(len(verified),2)
        self.assertEqual(self.calls[0][0],"person has credential")
        self.assertEqual(self.calls[2][0],"person has approval")
        self.assertEqual(rec["status"],"verified_shadow_candidate")
        self.assertTrue(rec["verified_candidate"])
        self.assertEqual(rows,[self.base,self.mid,self.end])
        self.assertEqual(rec["promotion"],"blocked")
        self.assertFalse(rec["index_write"])
        self.assertTrue(all(c[1]=={"public-p"} and c[2]==4 for c in self.calls))

    def test_foundation_laws_are_targets_not_premises(self):
        tasks=list(_foundation_tasks(self.root,self.store))
        self.assertTrue(any(t["kind"]=="foundation_law" and t["law_status"]=="draft_rule" for t in tasks))
        self.assertTrue(any(t["kind"]=="foundation_edge" and t["edge"]["subject"]=="impact" for t in tasks))
        self.assertTrue(all(t["reasoning_admission"] is False for t in tasks))
        self.assertTrue(any(t.get("depth")==2 and t["edge"]["subject"]=="momentum" for t in tasks))

    def test_bad_evidence_cannot_be_a_proof(self):
        _,rec=self.execute(lambda rows,stored:dict(status="verified_under_assumptions",proof_verified=True,
                                                evidence=[dict(evidence(self.mid),source_sha256="wrong")]))
        self.assertFalse(rec["verified_candidate"])
    def test_protect_existing_and_no_cross_scope(self):
        _,rec=self.execute(lambda *_:self.fail("proof"),binding=dict(proof_verified=True))
        self.assertEqual(rec["status"],"protected_existing_binding")
        _,rec=self.execute(lambda *_:self.fail("proof"),rows=[row(1,"private","private")])
        self.assertEqual(rec["status"],"invalid_seed_scope")
        self.assertEqual(self.calls,[])
    def test_scoped_lexicon_hop_uses_existing_budget_and_exact_hydration(self):
        import os
        from unittest.mock import patch,Mock
        self.graph.lexicon_candidates=Mock(return_value=[
            dict(document_id=self.mid["document_id"],source_sha256=sha256(self.mid["chunk_text"].encode()).hexdigest()),
            dict(document_id=self.end["document_id"],source_sha256="stale"),
            dict(document_id="private-p0001",source_sha256="secret")])
        self.app.index.current_chunks_by_ids=Mock(return_value=[self.mid,self.end,row(4,"secret","private")])
        self.app.index.search_allowed=lambda *a,**kw:[]
        with patch.dict(os.environ,{"CPU_LLM_KB_LEXICON_INDEX":"1","CPU_LLM_SEMANTIC_CHAIN":"0"}):
            rows,rec=self.execute(lambda *_:dict(status="unresolved"),binding={})
        self.assertEqual(rec["rounds"][0]["task"]["kind"],"kb_lexicon_lookup")
        self.assertEqual(rec["rounds"][0]["new_sources"],[dict(document_id=self.mid["document_id"],source_sha256=sha256(self.mid["chunk_text"].encode()).hexdigest())])
        self.assertNotIn("private-p0001",self.app.index.current_chunks_by_ids.call_args.args[0])
        self.assertLessEqual(len(rec["rounds"]),4)

    def test_search_budget(self):
        _,rec=self.execute(lambda *_:dict(status="unresolved"))
        self.assertLessEqual(len(self.calls),4)
        self.assertLessEqual(len(rec["new_sources"]),12)


if __name__=="__main__":
    unittest.main()

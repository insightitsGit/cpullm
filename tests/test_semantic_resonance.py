import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from cpu_llm.resonance_groups import ResonanceTags
from cpu_llm.semantic_resonance import recall_for_sun
from cpu_llm.semantic_hops import run_semantic_hops
from cpu_llm.foundation_store import bundled_foundation


def row(n, source="public"):
    return dict(document_id=f"{source}-p{n:04d}",chunk_text=f"source {n}",
                resonance_tag=dict(score=1.5,shared=["source"],expanded=True))


class SemanticResonanceTests(unittest.TestCase):
    def setUp(self):
        self.app=SimpleNamespace(resonance_tags_enabled=True,resonance_tags=object())
        self.base=row(1)

    def test_scoped_bounded_recall_preserves_dense_and_prior(self):
        def recall(app,q,rows,allowed):
            self.assertEqual(allowed,{"public-p"})
            self.assertEqual([r["document_id"] for r in rows],["public-p0002","public-p0001"])
            return [*rows,row(3,"private"),row(3),row(3),row(4)]
        rows,report=recall_for_sun(self.app,"test",[self.base],allowed={"public-p"},prior=[row(2)],limit=1,recall=recall)
        self.assertEqual(rows,[self.base,row(3)])
        self.assertEqual(report["status"],"recalled")
        self.assertFalse(report["index_write"])
        self.assertEqual(len(report["sources"]),1)
        self.assertNotIn("private",str(report))
        self.assertNotIn("source 3",str(report))

    def test_vector_ledger_lane_adds_scoped_rows_after_sentence_recall(self):
        def sentence(app,q,rows,allowed):
            return [*rows,row(2)]
        def ledger(app,q,rows,allowed):
            self.assertEqual([r["document_id"] for r in rows],["public-p0001","public-p0002"])
            return [row(3,"private"),row(2),row(3),row(4),row(5)],"recalled",1
        rows,report=recall_for_sun(self.app,"test",[self.base],allowed={"public-p"},
                                  recall=sentence,ledger_recall=ledger)
        self.assertEqual(rows,[self.base,row(2),row(3),row(4)])
        self.assertEqual(report["ledger_status"],"recalled")
        self.assertEqual(report["ledger_overlap"],1)
        self.assertEqual([r["kind"] for r in report["sources"]],
                         ["sentence_resonance","vector_word_coactivation","vector_word_coactivation"])
        self.assertNotIn("private",str(report))

    def test_disabled_historical_and_error(self):
        def fail(*args,**kw):
            raise RuntimeError("secret")
        for kwargs, status in [({"as_of":"2020-01-01"},"historical_query"),({},"unavailable")]:
            rows,report=recall_for_sun(self.app,"test",[self.base],allowed={"public-p"},recall=fail,**kwargs)
            self.assertEqual(rows,[self.base]);self.assertEqual(report["status"],status)
            self.assertNotIn("secret",str(report))
        self.app.resonance_tags_enabled=False
        _,report=recall_for_sun(self.app,"test",[self.base],allowed={"public-p"},recall=fail)
        self.assertEqual(report["status"],"not_configured")

    def test_existing_spread_is_read_only_and_scope_safe(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"tags.sqlite"
            tags=ResonanceTags(path)
            tags.add_chunks([("public-p0001","A copper conduit carries water."),
                            ("public-p0002","The conduit connects a reservoir."),
                            ("private-p0001","The copper conduit leads to secret records.")])
            before=path.read_bytes()
            result=tags.recall_candidates("copper conduit",allowed={"public-p"})
            self.assertEqual(result["status"],"ok")
            self.assertTrue(all(u["doc_id"].startswith("public-") for u in result["units"]))
            self.assertEqual(path.read_bytes(),before)

    def test_hops_use_contextual_recall_and_keep_proof_gate(self):
        self.app.foundation=bundled_foundation()
        self.app.index=SimpleNamespace(search_allowed=lambda *a,**kw:[],intent_for=lambda q:{})
        self.app.knowledge_graph=SimpleNamespace(semantic_for_documents=lambda *a,**kw:[])
        self.app.guard=SimpleNamespace(check=lambda q:SimpleNamespace(decision="allow"))
        calls=[]
        def helper(app,query,hits,**kw):
            calls.append(query)
            self.assertIn("legal permit",query)
            self.assertIn("The applicant",query)
            return [row(2)],dict(status="recalled",sources=[],index_write=False,promotion="blocked")
        binding=dict(goal=None,candidate_obligations=[dict(premises=[["applicant","has","permit",False,"asserted"]])])
        with patch("cpu_llm.semantic_hops.recall_for_sun",side_effect=helper):
            rows,receipt=run_semantic_hops(self.app,"Does the applicant have a legal permit?","The applicant applied.",
                [self.base],{},binding,allowed={"public-p"},expand=lambda app,q,rows,**kw:rows,
                verify=lambda *a:self.fail("uncompiled goal"))
        self.assertTrue(calls)
        self.assertEqual(rows,[self.base,row(2)])
        self.assertEqual(receipt["rounds"][0]["resonance"]["status"],"recalled")
        self.assertFalse(receipt["verified_candidate"])


if __name__=="__main__":
    unittest.main()

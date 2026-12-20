"""Score standalone candidates after inference, without altering native answers."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from cpu_llm.access import CallerContext

path=Path(__file__).resolve().parents[1]/"output/ai-discovery/policy-revisions/probe-historical-ingestion.py"
spec=importlib.util.spec_from_file_location("historical_standalone_probe",path)
probe=importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)


class HistoricalStandaloneProbeTests(unittest.TestCase):
    def setUp(self):
        self.app=SimpleNamespace(tenant_id="test",ask=Mock(side_effect=AssertionError("native answer called")),
             resonance=SimpleNamespace(ingest=Mock(),record_co_activation=Mock(),sleep=Mock()))
        self.caller=CallerContext.make("test","reader",{"public-p"})
        self.current={"public-p0001":"Evidence.","private-p0001":"Private."}
        self.top=[dict(document_id="public-p0001",chunk_text="Evidence.")]
        self.q=dict(id="example",evidences=["Evidence."])
        self.archive=SimpleNamespace(clean=lambda x:x,label=lambda q:"yes",
             evidence_coverage=lambda texts,gold:len(set(texts)&set(gold))/len(gold))
        self.receipt=dict(status="candidate_ready",promotion="blocked",index_write=False,
                           source_ids=["public-p0001"],verifier_replayed_candidate=False,
                           candidate_decision=None,trace={})

    def call(self,receipt):
        def provider(app,message,**options):
            self.assertIs(app,self.app)
            self.assertEqual(message,"Original scenario/query")
            self.assertEqual(options,{"context":self.caller})
            return receipt
        with patch("cpu_llm.semantic_understanding_node.run_semantic_understanding",side_effect=provider):
            return probe.standalone_case(self.app,"Original scenario/query",self.caller,
                                         self.current,self.top,self.q,self.archive)

    def test_candidates_are_not_native_answers(self):
        item,_=self.call(self.receipt)
        self.assertEqual(item["provider_evidence_recall"],1)
        self.assertFalse(item["candidate_verified"])
        self.assertFalse(item["verified_candidate_exact"])
        self.assertEqual(self.app.ask.call_count,0)

    def test_verified_candidate_separate_from_answer(self):
        item,_=self.call(dict(self.receipt,verifier_replayed_candidate=True,candidate_decision="yes"))
        self.assertTrue(item["verified_candidate_exact"])
        self.assertEqual(self.app.ask.call_count,0)

    def test_scope_and_no_promotion_are_required(self):
        for extra in (dict(source_ids=["private-p0001"]),dict(index_write=True),
                      dict(promotion="allowed"),dict(candidate_decision="yes")):
            with self.subTest(extra=extra),self.assertRaises(AssertionError):
                self.call(dict(self.receipt,**extra))

    def test_evidence_recall_does_not_mean_proof(self):
        item,_=self.call(dict(self.receipt,source_ids=[]))
        self.assertEqual(item["top10_recall"],1)
        self.assertEqual(item["provider_evidence_recall"],0)
        self.assertIsNone(item["candidate_decision"])

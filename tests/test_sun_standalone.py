import os
import unittest
from unittest.mock import patch, Mock
from types import SimpleNamespace
from hashlib import sha256
from cpu_llm.access import CallerContext
from cpu_llm.semantic_understanding_node import run_semantic_understanding
from cpu_llm.scenario_context import parse_standalone

class StandaloneTests(unittest.TestCase):
    def setUp(self):
        f=SimpleNamespace(release="test")
        self.app=SimpleNamespace(tenant_id="t",foundation=f,index=SimpleNamespace(foundation=f),
            knowledge_graph=SimpleNamespace(foundation=f),guard=SimpleNamespace(check=lambda q:SimpleNamespace(decision="allow")),
            ask=Mock(side_effect=AssertionError("app.ask must not run")))
        self.ctx=CallerContext.make("t","reader",{"public-p"},request_id="req")
        self.message="Is the applicant eligible?"
        self.text="The applicant is eligible."
        ev=dict(document_id="public-p0001",quote=self.text,start=0,end=len(self.text),source_sha256=sha256(self.text.encode()).hexdigest())
        self.candidate=dict(tenant_id="t",caller_id="reader",request_id="req",answer_status="derived_inference",
            passages=[dict(document_id=ev["document_id"],chunk_text=self.text)],answer_evidence=[ev],
            condition_binding=dict(status="verified_under_assumptions",proof_verified=True,decision="yes",proof=[dict(source=ev)]))
        self.provider=Mock(return_value=self.candidate)
        env=patch.dict(os.environ,{"CPU_LLM_SEMANTIC_NODE":"1","CPU_LLM_SEMANTIC_QUERY_GRAPH":"1"})
        env.start();self.addCleanup(env.stop)

    def test_explicit_no_scenario_and_same_validated_receipt(self):
        result=run_semantic_understanding(self.app,self.message,context=self.ctx,provider=self.provider)
        self.assertEqual(result["execution_mode"],"standalone")
        self.assertEqual(result["candidate_decision"],"yes")
        self.assertEqual(result["promotion"],"blocked")
        self.assertFalse(result["index_write"])
        self.assertEqual(self.provider.call_args.args[2]["scenario"],"")
        self.app.ask.assert_not_called()

    def test_scope_and_guard_before_provider(self):
        for ctx in (None,CallerContext.make("other","reader",{"public-p"}),CallerContext.make("t","reader",set())):
            self.assertEqual(run_semantic_understanding(self.app,self.message,context=ctx,provider=self.provider)["status"],"access_denied")
        self.app.guard.check=lambda q:SimpleNamespace(decision="deny")
        self.assertEqual(run_semantic_understanding(self.app,self.message,context=self.ctx,provider=self.provider)["status"],"guard_blocked")
        self.provider.assert_not_called()

    def test_strict_disabled_and_unsupported(self):
        self.assertEqual(run_semantic_understanding(self.app,"[strict-evidence]\n"+self.message,context=self.ctx,provider=self.provider)["status"],"strict_evidence")
        self.assertEqual(run_semantic_understanding(self.app,"What is the status?",context=self.ctx,provider=self.provider)["status"],"unsupported_request")
        with patch.dict(os.environ,{"CPU_LLM_SEMANTIC_NODE":"0"}):
            self.assertEqual(run_semantic_understanding(self.app,self.message,context=self.ctx,provider=self.provider)["status"],"disabled")
        self.provider.assert_not_called()

    def test_scope_integrity(self):
        self.candidate["passages"].append(dict(document_id="private-p0001",chunk_text="secret"))
        self.assertEqual(run_semantic_understanding(self.app,self.message,context=self.ctx,provider=self.provider)["status"],"invalid_candidate")

    def test_context_input(self):
        self.assertEqual(parse_standalone("Context:\nI am a registered individual.\nQuestions:\nIs the applicant eligible?")["execution_mode"],"standalone")

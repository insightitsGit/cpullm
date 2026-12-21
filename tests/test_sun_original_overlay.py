import unittest
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import Mock, patch

from cpu_llm.access import CallerContext
from cpu_llm.scenario_context import parse_scenario
from cpu_llm.sun_original_overlay import run_overlay, snapshot, FLAG


class OverlayTests(unittest.TestCase):
    def setUp(self):
        self.message="Context:\nI have purchased a new product.\nQuestions:\nCan I return it?"
        self.context=CallerContext.make("tenant","reader",{"public-p"},request_id="request")
        self.row=dict(document_id="public-p0001",chunk_text="Returns are permitted.")
        self.app=SimpleNamespace(tenant_id="tenant",foundation=SimpleNamespace(release="test"),
            guard=SimpleNamespace(check=Mock(return_value=SimpleNamespace(decision="allow"))),
            index=SimpleNamespace(strict_source_rows=Mock(return_value=([self.row],None)),
                                  current_chunks_by_ids=Mock(return_value=[self.row])))
        self.baseline=dict(message=self.message,tenant_id="tenant",caller_id="reader",request_id="request",
            scenario_context=parse_scenario(self.message),answer_status="partial",status="partial",answer=None,
            passages=[self.row],reply=dict(text="Unresolved.",answer_status="partial"),answer_evidence=[])
        self.snap=snapshot(self.app,self.context)
        self.app.index.strict_source_rows.reset_mock()

    def call(self, baseline=None, **opts):
        return run_overlay(self.app,self.message,self.baseline if baseline is None else baseline,
            context=self.context,original_snapshot=self.snap,**opts)

    def test_disabled_no_io(self):
        with patch.dict("os.environ",{FLAG:"0"}):
            self.assertEqual(self.call()["status"],"disabled")
        self.app.index.strict_source_rows.assert_not_called()

    @patch.dict("os.environ",{FLAG:"1"})
    def test_protected_no_io(self):
        for extra in (dict(answer_status="answered"),dict(proof_verified=True),
                      dict(answer_evidence=[{}]),dict(needs_clarification=True)):
            self.assertEqual(self.call(dict(self.baseline,**extra))["status"],"protected_baseline")
        self.app.index.strict_source_rows.assert_not_called()

    @patch.dict("os.environ",{FLAG:"1"})
    def test_identity_and_snapshot(self):
        self.assertEqual(self.call(dict(self.baseline,request_id="wrong"))["status"],"request_contract_mismatch")
        self.app.index.strict_source_rows.return_value=([dict(self.row,chunk_text="Changed.")],None)
        self.assertEqual(self.call()["status"],"snapshot_changed")

    @patch.dict("os.environ",{FLAG:"1"})
    def test_baseline_seed_tamper(self):
        b=dict(self.baseline,passages=[dict(self.row,chunk_text="Changed.")])
        self.assertEqual(self.call(b)["status"],"seed_mismatch")

    @patch.dict("os.environ",{FLAG:"1"})
    def test_exact_handoff_and_immutable_baseline(self):
        before=deepcopy(self.baseline)
        def execute(app,raw,plan,context,options,*,overlay_rows):
            self.assertEqual(overlay_rows,[self.row])
            self.assertEqual(plan,self.baseline["scenario_context"])
            return dict(passages=overlay_rows)
        def verifier(app,raw,msg,baseline,*,context,options,provider):
            provider(app,raw,baseline["scenario_context"],context,options)
            return dict(status="candidate_ready",verifier_replayed_candidate=False,candidate_decision=None)
        with patch("cpu_llm.scenario_context.execute_scenario",side_effect=execute) as run, \
             patch("cpu_llm.semantic_understanding_node._execute_receipt",side_effect=verifier):
            result=self.call()
        self.assertEqual(result["status"],"candidate_ready")
        self.assertFalse(result["verifier_replayed_candidate"])
        self.assertEqual(self.baseline,before)
        run.assert_called_once()
        self.assertEqual(len(result["handoff"]["original_sources"]),1)

    @patch.dict("os.environ",{FLAG:"1"})
    def test_snapshot_change_after_candidate_discards_it(self):
        self.app.index.strict_source_rows.side_effect=[([self.row],None),([dict(self.row,chunk_text="Changed.")],None)]
        with patch("cpu_llm.semantic_understanding_node._execute_receipt",return_value=dict(status="candidate_ready",
                    verifier_replayed_candidate=True,candidate_decision="yes")):
            result=self.call()
        self.assertEqual(result["status"],"snapshot_changed")
        self.assertFalse(result["verifier_replayed_candidate"])
        self.assertIsNone(result["candidate_decision"])

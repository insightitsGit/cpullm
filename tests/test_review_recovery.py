"""Draft validation is separate from historical readiness and production."""
import copy
import importlib.util
from pathlib import Path
import unittest

P = Path(__file__).resolve().parents[1] / "output/ai-discovery/policy-revisions/review_recovery.py"
spec = importlib.util.spec_from_file_location("review_recovery", P)
r = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r)


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.blobs = {"dev.json": "pinned", "documents.json": "pinned-docs"}
        self.q = {"draft": {"question": "Can I?", "scenario": "I own a tool", "url": "source",
                            "answers": ["SECRET GOLD"], "evidences": ["SECRET EVIDENCE"]}}
        self.docs = {"source": ["Tools are covered."]}
        self.fixture = {"protocol":"new-source-backed-draft-review-v1","status":"draft_not_reviewed",
            "original":False,"dataset_blobs":self.blobs,"cases":[{"id":"draft","state":"executable_draft",
              "modality":"obligation","predicate":"fact.owns_tool == true and fact.eligible == true",
              "line_ids":[1],"facts":{"owns_tool":{"value":True,"scenario_span":"own a tool"}},
              "unknown":{"key":"eligible","reason":"not stated"},"note":"draft"}]}

    def prepare(self):
        return r.prepare(self.fixture, ["original","draft"], {"original"}, self.q, self.docs, self.blobs, str)

    def test_packet_label_free_and_bound(self):
        packet, inputs = self.prepare()
        self.assertNotIn("SECRET", str(packet))
        self.assertFalse(packet["approved"])
        self.assertEqual(inputs["draft"][1], None)
        self.assertEqual(inputs["draft"][-2], {"owns_tool":True})
        self.assertEqual(packet["cases"][0]["candidate"]["fact_bindings"][0]["start"], 2)

    def test_reject_bad_fact_or_label(self):
        entry = self.fixture["cases"][0]
        entry["facts"]["owns_tool"]["scenario_span"] = "not in scenario"
        with self.assertRaises(ValueError): self.prepare()
        entry["facts"]["owns_tool"]["scenario_span"] = "own a tool"
        entry["expected"] = "yes"
        with self.assertRaises(ValueError): self.prepare()

    def test_no_original_override_or_duplicate(self):
        entry = self.fixture["cases"][0]
        self.fixture["cases"].append(copy.deepcopy(entry))
        with self.assertRaises(ValueError): self.prepare()
        self.fixture["cases"].pop()
        entry["id"] = "original"
        with self.assertRaises(ValueError): self.prepare()

    def test_reject_missing_binding_invalid_line_or_known_unknown(self):
        entry = self.fixture["cases"][0]
        entry["line_ids"] = [2]
        with self.assertRaises(ValueError): self.prepare()
        entry["line_ids"] = [1]
        entry["unknown"]["key"] = "owns_tool"
        with self.assertRaises(ValueError): self.prepare()
        entry["unknown"]["key"] = "unbound"
        with self.assertRaises(ValueError): self.prepare()

    def test_deferred_has_no_executable_input(self):
        self.fixture["cases"] = [{"id":"draft","state":"deferred","note":"not enough evidence"}]
        packet, inputs = self.prepare()
        self.assertEqual(inputs,{})
        self.assertNotIn("candidate",packet["cases"][0])

    def test_refuse_unreplayed_decision(self):
        _, inputs = self.prepare()
        evaluate = lambda *a: {"decision":"yes","evidence":[]}
        with self.assertRaises(ValueError):
            r.execute("draft","Can I?",inputs["draft"],[],[],set(),evaluate,lambda *a:False)
        receipt = r.execute("draft","Can I?",inputs["draft"],[],[],set(),evaluate,lambda *a:True)
        self.assertFalse(receipt["authoritative"])

if __name__ == "__main__":
    unittest.main()

"""Score gates preserve every original match; missing is not zero accuracy."""
import copy
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

P = Path(__file__).resolve().parents[1] / "output/ai-discovery/policy-revisions/check-reviewed-baseline.py"
spec = importlib.util.spec_from_file_location("reviewed_gate", P)
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)


def record():
    # Synthetic scorer unit control, not the archived benchmark input.
    ids = ["synthetic-"+str(i) for i in range(18)] + list(g.MISSES)
    return {"summary":{"full_label_matches":18}, "cases":[
        dict(id=k,expected="yes",full_decision="yes" if i<18 else "no",
             status="answered",reply="synthetic",trace={"stages":[{}]})
        for i,k in enumerate(ids)]}


class GateTests(unittest.TestCase):
    def test_missing_is_blocked_no_live_score(self):
        with TemporaryDirectory() as d:
            root=Path(d)
            (root/g.ARCHIVE).write_text(json.dumps(record()))
            r=g.readiness(root)
            self.assertEqual(r["status"],"blocked_missing_inputs")
            self.assertEqual(r["historical_exact"],18)
            self.assertIsNone(r["live_exact"])
            self.assertEqual(r["acceptance_gate"],"blocked")
            self.assertEqual(len(r["missing_inputs"]),6)

    def test_presence_is_not_execution(self):
        with TemporaryDirectory() as d:
            root=Path(d)
            (root/g.ARCHIVE).write_text(json.dumps(record()))
            for p in g.INPUTS: (root/p).touch()
            m=root/"snapshot.json";m.touch()
            r=g.readiness(root,snapshot_manifest=m)
            self.assertEqual(r["status"],"inputs_present_not_executed")
            self.assertIsNone(r["live_exact"])
            self.assertEqual(r["acceptance_gate"],"blocked")

    def test_same_total_cannot_hide_regression(self):
        a=record(); b=copy.deepcopy(a)
        self.assertEqual(g.compare(a,b)["score_gate"],"pass")
        b["cases"][0]["full_decision"]="no"
        b["cases"][-1]["full_decision"]="yes"
        v=g.compare(a,b)
        self.assertEqual(v["exact"],18)
        self.assertEqual(v["score_gate"],"fail")
        self.assertEqual(v["regressed"],["synthetic-0"])

    def test_case_change_and_unavailable_rejected(self):
        a=record(); b=copy.deepcopy(a)
        b["cases"][0]["status"]="unavailable"
        with self.assertRaises(ValueError):g.compare(a,b)
        b=copy.deepcopy(a); b["cases"].reverse()
        with self.assertRaises(ValueError):g.compare(a,b)

if __name__=="__main__":unittest.main()

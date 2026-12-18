"""Semantic graph mechanism tests; not an open-language benchmark."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
from cpu_llm.semantic_query_graph import prompt_graph,source_graph,align_candidates
from cpu_llm.foundation_store import bundled_foundation
from cpu_llm.knowledge_graph import KnowledgeGraph
from test_condition_binding import solve


class SharedSemanticGraph(unittest.TestCase):
    def setUp(self):
        self.flags=patch.dict(os.environ,{"CPU_LLM_SEMANTIC_QUERY_GRAPH":"1"})
        self.flags.start()
        self.addCleanup(self.flags.stop)

    def test_explicit_natural_forms_and_adversaries(self):
        docs=[("lab-p0001","The controller enables transfer if the link is ready and the terminal is active. The link is ready if the link is up. The terminal is active if the terminal is running.")]
        cases=[
            ("Does that mean the controller enables transfer?","The link is up and the terminal is running.","yes"),
            ("Does the controller enable transfer?","The link is ready and the terminal is active.","yes"),
            ("Does the controller enable transfer?","The link is up and the terminal isn't active.",None),
            ("Does the controller enable transfer?","The link is up or the terminal is running.",None),
            ("Does the controller enable transfer?","The link is up and the terminal is running. The terminal isn't running.",None),
            ("Does the controller enable transfer?","The link is up and the terminal is running if the switch is on.",None),
            ("Does the controller enable transfer?","The link is up and it is running.",None),
            ("Does that mean the controller may enable transfer?","The link is up and the terminal is running.",None),
            ("Does that mean transfer enables the controller?","The link is up and the terminal is running.",None),
            ("Does that mean the controller enables transfer?","The high link is up and the terminal is running.",None),
            ("Does that mean the controller enables transfer?","I assume the link is ready and the terminal is active.",None),
            ("Does the controller enable transfer?","The link is available and the terminal is running.",None),
        ]
        for q,scenario,expected in cases:
            with self.subTest(q=q,scenario=scenario):
                r=solve(docs,q,scenario)
                self.assertEqual(r["decision"],expected,r)
                self.assertEqual(r["proof_verified"],expected is not None)
                if expected:
                    self.assertTrue(r["evidence"])
        with patch.dict(os.environ,{"CPU_LLM_SEMANTIC_QUERY_GRAPH":"0"}):
            self.assertIsNone(solve(docs,*cases[0][:2])["decision"])

    def test_contracted_source_and_assumption_replayed(self):
        docs=[("lab-p0001","The monitor doesn't support transfer if the relay is active.")]
        self.assertEqual(solve(docs,"Does the monitor support transfer?","The relay is active and the casing is intact.")["decision"],"no")
        docs=[("lab-p0001","The pump enables flow unless the seal is damaged.")]
        self.assertEqual(solve(docs,"Does the pump enable flow?","The seal isn't damaged and the casing is intact.")["decision"],"yes")
        self.assertIsNone(solve(docs,"Does the pump enable flow?","The casing is intact and the seal is dry.")["decision"])

    def test_scenario_first_route_requires_complete_parse(self):
        from cpu_llm.scenario_context import parse_scenario
        p=parse_scenario("The link is up and the terminal is running. Does that mean the controller enables transfer?")
        self.assertEqual(p["question"],"Does that mean the controller enables transfer?")
        self.assertEqual(p["scenario"],"The link is up and the terminal is running.")
        self.assertIsNone(parse_scenario("The link is up or the terminal is running. Does that mean the controller enables transfer?"))

    def test_same_atom_representation_and_source_span(self):
        text="The link is ready."
        src=source_graph(text)
        query=prompt_graph("Is the link ready?","The link is ready and the casing isn't damaged.")
        f=src["frames"][0]; q=query["frames"][0]
        for k in ("subject","predicate","object","polarity","modality","representation"):
            self.assertEqual(f[k],q[k])
        self.assertEqual(text[f["start"]:f["end"]],f["text"])
        self.assertFalse(query["index_write"])
        self.assertEqual(query["assumptions"][1]["atom"],("casing","has_state","damaged",True,"asserted"))
        self.assertTrue(all(not f["reasoning_admission"] for f in query["frames"]))

    def test_persistent_source_vector_reuse_scope_and_stale_hash(self):
        from vectorprism.tensor_contract import PSMTensorContract as C
        calls=[]
        def encode(phrases):
            calls.extend(phrases)
            return [np.full(C.TOTAL_DIM,0.001,dtype=np.float32) for _ in phrases]
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"kg.db"
            graph=KnowledgeGraph(path,foundation=bundled_foundation(),model_version="test",
                                 enabled_channels={"dense":True},encode_texts=encode)
            public="The pump causes flow if the valve is open."
            secret="The pump causes flow."
            graph.replace([("lab-p0001",public),("secret-p0001",secret)])
            rows=[dict(document_id="lab-p0001",chunk_text=public),dict(document_id="secret-p0001",chunk_text=secret)]
            before=path.read_bytes()
            stored=graph.semantic_for_documents(rows,allowed={"lab-p"})
            self.assertEqual([g["document_id"] for g in stored],["lab-p0001"])
            self.assertTrue(stored[0]["endpoint_tensors"])
            self.assertFalse(graph.semantic_for_documents([dict(rows[0],chunk_text=public+" changed")]))
            calls.clear()
            query=prompt_graph("Does the pump cause flow?","The casing is intact.")
            align=align_candidates(query,stored,graph)
            self.assertTrue(align)
            self.assertEqual(set(align[0]["channels"]),{"dense","relational","disentangled","hyperbolic","identity","causal"})
            self.assertAlmostEqual(align[0]["channels"]["dense"]["subject"],1)
            self.assertEqual(align[0]["channels"]["causal"]["status"],"disabled")
            self.assertTrue(all(not a["reasoning_admission"] for a in align))
            self.assertEqual(set(calls),{"pump","flow","casing","intact"})
            self.assertEqual(before,path.read_bytes())
            graph.delete_prefix("lab-p")
            self.assertFalse(graph.semantic_for_documents(rows,allowed={"lab-p"}))


if __name__=="__main__":
    unittest.main()

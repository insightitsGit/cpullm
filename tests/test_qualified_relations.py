import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from cpu_llm.foundation_store import bundled_foundation
from cpu_llm.qualified_relations import extract_qualified,valid_record,query_profile
from cpu_llm.knowledge_graph import KnowledgeGraph,extract_facts
from cpu_llm.semantic_foundation import relation_context,interpret
from cpu_llm.foundation_reasoning import evaluate_claim
from cpu_llm.scenario_context import parse_scenario


class QualifiedRelationsTest(unittest.TestCase):
    def setUp(self):
        self.store=bundled_foundation()

    def test_explicit_qualifications_never_become_proof(self):
        text="If the valve is closed, pressure may increase temperature.\nThe valve does not require lubrication.\nOperators must not open the gate unless pressure decreases."
        rows=extract_qualified("plant",text,self.store)
        self.assertEqual(len(rows),3)
        self.assertEqual((rows[0]["predicate"],rows[0]["modality"]),("increases","may"))
        self.assertEqual(rows[0]["qualifications"][0]["marker"],"if")
        self.assertEqual((rows[1]["predicate"],rows[1]["polarity"]),("requires","negative"))
        self.assertEqual((rows[2]["predicate"],rows[2]["polarity"]),("obligation","negative"))
        self.assertEqual(rows[2]["qualifications"][0]["marker"],"unless")
        self.assertTrue(all(valid_record(r,"plant",text,self.store.release) for r in rows))
        self.assertTrue(all(r["reasoning_admission"] is False for r in rows))
        self.assertFalse(extract_facts("plant",text,foundation=self.store))
        self.assertFalse(valid_record(rows[0],"plant",text+" ",self.store.release))

    def test_scope_and_current_source_and_node_contract(self):
        text="Pressure may cause damage if the valve is closed."
        with tempfile.TemporaryDirectory() as temp:
            graph=KnowledgeGraph(Path(temp)/"graph.db",foundation=self.store)
            graph.replace([("plant-p0001",text),("secret-p0001",text)])
            profile=interpret("Can pressure cause damage?",self.store)
            rows=graph.qualified_neighborhood(profile["qualified"],allowed={"plant-p"})
            self.assertEqual([r["document_id"] for r in rows],["plant-p0001"])
            self.assertFalse(graph.qualified_neighborhood(profile["qualified"],allowed=set()))
            self.assertFalse(rows[0]["channel_assessment"]["channels"]["causal"]["symbolic_supported"])
            result=relation_context([dict(document_id="plant-p0001",chunk_text=text,qualified_evidence=rows)],profile,{"plant-p"})
            self.assertEqual(len(result["qualified_statements"]),1)
            panel=evaluate_claim("Pressure","causes","damage",result,node_get=lambda n:self.fail(n))
            nodes={r["node"]:r["status"] for r in panel["nodes"]}
            self.assertEqual(nodes["causal"],"needs_input")
            self.assertEqual(nodes["modal"],"needs_input")
            self.assertEqual(nodes["nonmonotonic"],"needs_input")
            self.assertEqual(nodes["deductive"],"needs_input")
            self.assertFalse(panel["source_statements"])
            self.assertFalse(relation_context([dict(document_id="plant-p0001",chunk_text=text+" changed",qualified_evidence=rows)],profile)["qualified_statements"])
            graph.replace([("plant-p0001","The valve is blue.")],prefix="plant-p")
            self.assertFalse(graph.qualified_neighborhood(profile["qualified"],allowed={"plant-p"}))
            graph.delete_prefix("secret-p")
            self.assertFalse(graph.qualified_neighborhood(profile["qualified"]))

    def test_scenario_parsing_preserves_unverified_context(self):
        question="Can it operate safely?"
        context="The valve is closed and the pressure is rising."
        for prompt in [question+" "+context,"Context:\n"+context+"\nQuestions:\n"+question]:
            parsed=parse_scenario(prompt)
            self.assertEqual(parsed["question"],question)
            self.assertEqual(parsed["scenario"],context)
            self.assertEqual(parsed["scenario_status"],"user_supplied_unverified")
        self.assertIsNone(parse_scenario(question+" Can it be repaired?"))
        self.assertIsNone(parse_scenario(question+" "+context+" Explain the readings."))
        self.assertIsNone(parse_scenario("What is the valve? "+context))

    def test_no_inferred_candidate_from_cooccurrence(self):
        self.assertFalse(extract_qualified("p","Valve pressure damage temperature.",self.store))
        self.assertFalse(extract_qualified("p","Valve causes damage?",self.store))

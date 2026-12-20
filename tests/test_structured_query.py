"""Controlled A -> compiler -> existing B verifier conditional contract."""
import os
import unittest
from hashlib import sha256
from unittest.mock import patch
from cpu_llm.logical_compiler import compile_prompt, source_compilation
from cpu_llm.logical_binding import bind_compiled
from cpu_llm.semantic_language_plan import build_language_plan
from cpu_llm.semantic_query_graph import prompt_graph

QUESTION="Is the applicant eligible if the applicant is registered?"
SOURCE="If the applicant is registered, the applicant is eligible."
FLAGS={"CPU_LLM_STRUCTURED_QUERY":"1","CPU_LLM_SEMANTIC_NODE":"1","CPU_LLM_LOGICAL_COMPILER":"1",
       "CPU_LLM_COMPOSITIONAL_COMPILER":"0"}
DOC="public-p0001"

def verify(source=SOURCE,question=QUESTION,scenario="",scope=None):
    rows=[dict(document_id=DOC,chunk_text=source)]
    graphs=[dict(document_id=DOC,source_sha256=sha256(source.encode()).hexdigest(),
                 logical_compilation=source_compilation(source))]
    return bind_compiled(rows,graphs,question,scenario,release="test-v1",scope={DOC} if scope is None else scope)

class StructuredQueryTests(unittest.TestCase):
    def setUp(self):
        flags=patch.dict(os.environ,FLAGS)
        flags.start();self.addCleanup(flags.stop)

    def test_shared_structure_and_verified_conditional(self):
        request=compile_prompt(QUESTION,"")
        self.assertEqual(request["assumptions"],[])
        structure=request["conditional_query"]
        self.assertEqual(structure["condition"]["status"],"hypothetical_condition_not_asserted")
        for field in ("goal","marker","condition"):
            part=structure[field]
            self.assertEqual(QUESTION[part["start"]:part["end"]],part["text"])
        plan=build_language_plan(QUESTION,"",prompt_graph(QUESTION,""),[],[],scope={DOC})
        self.assertEqual(plan["conditional_query"],structure)
        self.assertFalse(plan["reasoning_admission"])
        result=verify()
        self.assertTrue(result["proof_verified"])
        self.assertEqual(result["status"],"verified_conditional")
        self.assertEqual(result["decision"],"conditional")
        self.assertTrue(result["conditional_implication_only"])
        self.assertFalse(result["conditional_on_user_scenario"])
        self.assertEqual(result["branches"][0]["decision"],"yes")
        self.assertEqual(result["branches"][0]["sufficient_conditions"],[structure["condition"]["atom"]])
        self.assertEqual(result["evidence"][0]["quote"],SOURCE)
        self.assertEqual(result["assumptions"][0]["status"],"hypothetical_condition_not_asserted")
        self.assertFalse(result["index_write"])

    def test_negative_consequence_not_unconditional_no(self):
        result=verify("If the applicant is registered, the applicant is not eligible.")
        self.assertEqual(result["decision"],"conditional")
        self.assertEqual(result["branches"][0]["decision"],"no")

    def test_unsupported_or_ambiguous_ast_abstains(self):
        for question in (
            "Is the applicant eligible if she is registered?",
            "Is the applicant eligible if the applicant is registered or active?",
            "Is the applicant eligible if the applicant is registered and active?",
            "Is the applicant eligible only if the applicant is registered?",
            "Is the applicant eligible if the applicant is registered if the permit is active?",
            "Is the applicant eligible if the applicant might be registered?",
            "Is the applicant eligible if the applicant is registered, and the permit is valid?",
        ):
            with self.subTest(question=question):
                self.assertIsNone(compile_prompt(question,"")["goal"])
                self.assertFalse(verify(question=question)["proof_verified"])

    def test_no_proof_without_source_or_with_conflict(self):
        self.assertFalse(verify("The applicant is registered.")["proof_verified"])
        self.assertFalse(verify(scope={"private-p"})["proof_verified"])
        self.assertFalse(verify(scenario="She is registered.")["proof_verified"])
        self.assertEqual(verify(scenario="The applicant is not registered.")["status"],"conflicting_assumptions")
        self.assertFalse(verify("If the applicant is active, the applicant is eligible.")["proof_verified"])
        self.assertFalse(verify(question="Is the applicant registered if the applicant is registered?")["proof_verified"])

    def test_each_gate_defaults_off(self):
        for flag in FLAGS.keys()-{"CPU_LLM_COMPOSITIONAL_COMPILER"}:
            with patch.dict(os.environ,{flag:"0"}):
                self.assertIsNone(compile_prompt(QUESTION,"")["goal"])
                self.assertFalse(verify()["proof_verified"])

if __name__=="__main__":
    unittest.main()

"""Controlled exact A reference and B IF/UNLESS grammar; real verifier."""
import os
import unittest
from hashlib import sha256
from unittest.mock import patch
from cpu_llm.logical_compiler import compile_prompt, source_compilation
from cpu_llm.logical_binding import bind_compiled
from cpu_llm.semantic_language_plan import build_language_plan
from cpu_llm.semantic_query_graph import prompt_graph

FLAGS={"CPU_LLM_CONTEXTUAL_REFERENCE":"1","CPU_LLM_COMBINED_RULES":"1",
       "CPU_LLM_SEMANTIC_NODE":"1","CPU_LLM_LOGICAL_COMPILER":"1"}
Q="Is that applicant eligible?"
A="The applicant is registered."
B="The applicant is eligible if the applicant is registered, unless the applicant is suspended."
DOC="public-p0001"

def verify(q=Q,a=A,b=B,scope=None,stored=None):
    rows=[dict(document_id=DOC,chunk_text=b)]
    g=[dict(document_id=DOC,source_sha256=sha256(b.encode()).hexdigest(),
            logical_compilation=source_compilation(b))] if stored is None else stored
    return bind_compiled(rows,g,q,a,release="test",scope={DOC} if scope is None else scope)

class ContextualRuleTests(unittest.TestCase):
    def setUp(self):
        env=patch.dict(os.environ,FLAGS)
        env.start();self.addCleanup(env.stop)

    def test_exact_reference_span_and_proof(self):
        p=compile_prompt(Q,A)
        self.assertEqual(p["goal"],("applicant","has_state","eligible",False,"asserted"))
        ref=p["reference_binding"]
        span=ref["query_span"]
        self.assertEqual(Q[span["start"]:span["end"]],"that applicant")
        for witness in ref["antecedents"]:
            self.assertEqual(A[witness["start"]:witness["end"]],witness["text"])
        self.assertFalse(ref["reasoning_admission"])
        plan=build_language_plan(Q,A,prompt_graph(Q,A),[],[],scope={DOC})
        self.assertEqual(plan["reference_binding"],ref)
        result=verify(b="If the applicant is registered, the applicant is eligible.")
        self.assertTrue(result["proof_verified"])
        self.assertEqual(result["decision"],"yes")
        self.assertTrue(result["conditional_on_user_scenario"])

    def test_no_guessed_references(self):
        for q,a in [(Q,""),(Q,"The customer is registered."),(Q,A+" The other applicant is active."),
                    (Q,A+" She is registered."),(Q,"The applicant causes the problem."),
                    ("Is she eligible?",A),("Is that applicant eligible if the applicant is active?",A)]:
            with self.subTest(q=q,a=a):
                self.assertIsNone(compile_prompt(q,a)["goal"])
                self.assertFalse(verify(q=q,a=a)["proof_verified"])

    def test_source_exception_preserved(self):
        comp=source_compilation(B)
        self.assertEqual(comp["blocked"],0)
        rule=comp["rules"][0]["rule"]
        self.assertEqual(rule["exceptions"],[["applicant","has_state","suspended",False,"asserted"]])
        self.assertIn(["applicant","has_state","suspended",True,"asserted"],rule["premises"])
        conditional=verify()
        self.assertEqual(conditional["status"],"verified_conditional")
        self.assertEqual(conditional["branches"][0]["sufficient_conditions"],[("applicant","has_state","suspended",True,"asserted")])
        self.assertEqual(conditional["branches"][0]["decision"],"yes")
        self.assertEqual(verify(a=A+" The applicant is not suspended.")["decision"],"yes")
        self.assertFalse(verify(a=A+" The applicant is suspended.")["proof_verified"])
        self.assertFalse(verify(a=A+" The applicant is suspended. The applicant is not suspended.")["proof_verified"])

    def test_scope_and_tamper(self):
        self.assertFalse(verify(scope={"private-p"})["proof_verified"])
        g=dict(document_id=DOC,source_sha256=sha256(B.encode()).hexdigest(),logical_compilation=source_compilation(B))
        g["logical_compilation"]["rules"][0]["rule"]["exceptions"]=[]
        self.assertEqual(verify(stored=[g])["status"],"unresolved_source_language")

    def test_unsupported_source_scope(self):
        for source in (
            "The applicant is eligible if the applicant is registered, unless the applicant is not suspended.",
            "The applicant is eligible only if the applicant is registered, unless the applicant is suspended.",
            "The applicant is eligible if the applicant is registered or active, unless the applicant is suspended.",
            "The applicant is eligible if the applicant is registered, unless the applicant is suspended, or inactive.",
            "The applicant is eligible if the applicant is registered, unless the applicant is suspended if the permit is active.",
        ):
            with self.subTest(source=source):
                self.assertEqual(source_compilation(source)["rules"],[])
                self.assertFalse(verify(b=source)["proof_verified"])

    def test_flag_off_and_source_reingestion(self):
        with patch.dict(os.environ,{"CPU_LLM_CONTEXTUAL_REFERENCE":"0"}):
            self.assertIsNone(compile_prompt(Q,A)["goal"])
        with patch.dict(os.environ,{"CPU_LLM_COMBINED_RULES":"0"}):
            self.assertEqual(source_compilation(B)["rules"],[])
            old=dict(document_id=DOC,source_sha256=sha256(B.encode()).hexdigest(),logical_compilation=source_compilation(B))
        self.assertFalse(verify(stored=[old])["proof_verified"])

if __name__=="__main__":
    unittest.main()

"""Proof replay, conditional surface and fail-closed Group D controls."""
import copy
import os
import unittest
from hashlib import sha256
from unittest.mock import patch
from cpu_llm.logical_compiler import source_compilation
from cpu_llm.logical_binding import bind_compiled
from cpu_llm.prism_wisdom import assess, run_prism_wisdom
from cpu_llm.conditional_realization import audit_render, render_outcome

DOC="public-p0001"
Q="Is that applicant eligible?"
A="The applicant is registered."
B="The applicant is eligible if the applicant is registered, unless the applicant is suspended."

class WisdomTests(unittest.TestCase):
    def setUp(self):
        env=patch.dict(os.environ,{"CPU_LLM_CONTEXTUAL_REFERENCE":"1","CPU_LLM_COMBINED_RULES":"1",
                                   "CPU_LLM_STRUCTURED_QUERY":"1","CPU_LLM_LOGICAL_COMPILER":"1","CPU_LLM_SEMANTIC_NODE":"1"})
        env.start(); self.addCleanup(env.stop)

    def inputs(self,q=Q,a=A,b=B):
        rows=[dict(document_id=DOC,chunk_text=b)]
        graph=[dict(document_id=DOC,source_sha256=sha256(b.encode()).hexdigest(),
                    logical_compilation=source_compilation(b))]
        binding=bind_compiled(rows,graph,q,a,release="test",scope={DOC})
        receipt=dict(status="candidate_ready",source_ids=[DOC],
                     verifier_replayed_candidate=binding["proof_verified"],
                     trace=dict(condition_binding=binding,logical_compilation=binding))
        return dict(passages=rows),receipt

    def assess(self,q=Q,a=A,b=B,inputs=None,scope=None):
        candidate,receipt=inputs if inputs is not None else self.inputs(q,a,b)
        return assess(candidate,receipt,question=q,scenario=a,scope={DOC} if scope is None else scope,
                      request_id="request",release="test")

    def test_missing_exception_conditional(self):
        result=self.assess()
        self.assertEqual(result["status"],"verified_conditional",result)
        self.assertIn("if the applicant is not suspended",result["rendered_text"])
        self.assertIn("Under the supplied scenario",result["rendered_text"])
        self.assertEqual(result["research_tasks"][0]["atom"],["applicant","has_state","suspended",True,"asserted"])
        self.assertEqual(result["outcomes"][0]["independent_source_count"],"not_established")
        self.assertEqual(result["budget"],dict(additional_searches=0,additional_node_calls=0))
        self.assertEqual(result,self.assess())
        self.assertFalse(result["index_write"])
        self.assertEqual(result["promotion"],"blocked")

    def test_true_exception_and_contradiction(self):
        yes=self.assess(a=A+" The applicant is not suspended.")
        self.assertEqual(yes["status"],"verified",yes)
        self.assertFalse(yes["research_tasks"])
        no=self.assess(a=A+" The applicant is suspended.")
        self.assertEqual(no["status"],"unknown",no)
        conflict=self.assess(a=A+" The applicant is suspended. The applicant is not suspended.")
        self.assertEqual(conflict["status"],"conflicting",conflict)

    def test_explicit_query_condition_is_not_research_target(self):
        result=self.assess(q="Is the applicant eligible if the applicant is registered?",a="",
                           b="If the applicant is registered, the applicant is eligible.")
        self.assertEqual(result["status"],"verified_conditional",result)
        self.assertEqual(result["rendered_text"],"If the applicant is registered, then the applicant is eligible.")
        self.assertFalse(result["research_tasks"])

    def test_tampering_and_source_scope(self):
        for kind in ("quote","head","condition","scope","raw"):
            c,r=self.inputs()
            branch=r["trace"]["condition_binding"]["branches"][0]
            if kind=="quote":branch["proof"][0]["source"]["quote"]="invented"
            if kind=="head":branch["proof"][0]["head"]=("applicant","has_state","approved",False,"asserted")
            if kind=="condition":branch["sufficient_conditions"]=[("applicant","has_state","wealthy",False,"asserted")]
            result=self.assess(inputs=(c,r),scope={"private"} if kind=="scope" else None,
                               q="Is the applicant active?" if kind=="raw" else Q)
            self.assertEqual(result["status"],"incomplete",(kind,result))
            self.assertIsNone(result["rendered_text"])

    def test_render_mutations_and_modality(self):
        outcome=self.assess()["outcomes"][0]
        text=outcome["rendered_text"]
        self.assertTrue(audit_render(outcome,text))
        for changed in (text.replace("not ",""),text.replace("if ",""),text.replace("eligible","approved"),
                        text.replace("applicant","customer"),text.replace("Under the supplied scenario, ","")):
            self.assertFalse(audit_render(outcome,changed))
        modal=copy.deepcopy(outcome)
        modal["conclusion"][-1]="possible"
        self.assertIsNone(render_outcome(modal))

    def test_flag_disabled(self):
        with patch.dict(os.environ,{"CPU_LLM_PRISM_WISDOM":"0"}):
            self.assertEqual(run_prism_wisdom(None,"",context=None)["status"],"disabled")

if __name__=="__main__":
    unittest.main()

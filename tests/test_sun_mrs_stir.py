"""Offline-only candidate invariants; no ACE installation required."""
import unittest
from cpu_llm.sun_mrs_stir import classify_failure, project_segment, spelling_candidates


class Dictionary:
    word_frequency={"parcel":100,"peril":20}
    def unknown(self, words):return set(words)&{"percel"}
    def candidates(self, word):return {"parcel"}


class TestStir(unittest.TestCase):
    def test_failure_diagnostics(self):
        self.assertEqual(classify_failure(dict(status="process_error",stderr="NOTE: hit RAM limit while unpacking\nNOTE: 0 readings")),"resource_limit")
        self.assertEqual(classify_failure(dict(status="process_error",stderr="NOTE: 0 readings")),"no_parse")
        self.assertEqual(classify_failure(dict(status="process_error",stderr="segmentation fault")),"process_error")

    def test_reversible_spelling_candidate(self):
        text="a percel"
        segment=dict(raw=text,text=text,start=0,end=len(text),offset_map=[[i,i+1] for i in range(len(text))])
        choices=spelling_candidates(segment,Dictionary())
        self.assertEqual([x["text"] for x in choices],["a parcel"])
        self.assertEqual(choices[0]["normalization"]["original_span"],[2,8])
        self.assertEqual(segment["text"],text)
        self.assertEqual(len(choices[0]["text"]),len(choices[0]["offset_map"]))

    def test_scope_and_no_proof(self):
        reading=dict(well_formed=True,top="h0",index="e1",variables={"e1":{"SF":"prop"},"e2":{},"x3":{}},
                     hcons=[dict(hi="h0",relation="qeq",lo="h1"),dict(hi="h2",relation="qeq",lo="h3")],icons=[],
                     eps=[dict(predicate="neg",label="h1",args={"ARG0":"e1","ARG1":"h2"},original_span=[0,3]),
                          dict(predicate="_cause_v_1",label="h3",args={"ARG0":"e2","ARG1":"x3","ARG2":"i4"},original_span=[4,9])])
        segment=dict(text="not cause",start=0,end=9,status="parsed",readings=[reading])
        for origin in ("A_question","A_scenario","B_source"):
            output=project_segment(segment,origin)
            self.assertFalse(output["executable"])
            self.assertFalse(output["reasoning_admission"])
            alt=output["alternatives"][0]
            self.assertIn("scope_or_modality_not_compiled",alt["blockers"])
            self.assertIn("implicit_argument",alt["blockers"])
            self.assertEqual(alt["predicates"][1]["root_candidates"],["causes"])
            self.assertEqual(alt["predicates"][0]["roles"][1]["scope_constraints"][0]["ep_indices"],[1])
            self.assertFalse(alt["predicates"][1]["source_grounded"])


    def test_nouns_not_actions_and_scope_diagnostics(self):
        names=["_impact_n_1","_need_v_qmodal","_or_c","_a_q","ellipsis_ref","_colon_p_namely"]
        reading=dict(well_formed=True,top="h0",index="e1",variables={},hcons=[],icons=[],
                     eps=[dict(predicate=n,label=f"h{i}",args={},original_span=None) for i,n in enumerate(names)])
        output=project_segment(dict(text="impact need or a",start=0,end=16,status="parsed",readings=[reading]),"A_question")
        alt=output["alternatives"][0]
        self.assertEqual(alt["predicates"][0]["root_candidates"],[])
        self.assertIn("impact",alt["predicates"][0]["concept_candidates"])
        for reason in ("scope_or_modality_not_compiled","coordination_scope_not_compiled",
                       "quantifier_scope_not_compiled","reference_not_bound","fragment_or_list_context_required"):
            self.assertIn(reason,alt["blockers"])


if __name__=="__main__":unittest.main()

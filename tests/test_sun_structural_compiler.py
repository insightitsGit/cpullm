"""Structural compiler, exact source replay and request-local identity controls."""
import os
import unittest
from hashlib import sha256
from types import SimpleNamespace
from unittest.mock import patch
from cpu_llm.logical_compiler import compile_atom,compile_prompt,compile_rules,source_compilation
from cpu_llm.logical_binding import bind_compiled
from cpu_llm.prism_wisdom import assess
from cpu_llm.sun_source_structure import observation,identity_observations
from cpu_llm.semantic_section_scope import hydrate_section_candidates

FLAGS={"CPU_LLM_SUN_STRUCTURAL_COMPILER":"1","CPU_LLM_LOGICAL_COMPILER":"1",
       "CPU_LLM_SUN_RELATION_COMPILER":"1","CPU_LLM_COMPOSITIONAL_COMPILER":"1",
       "CPU_LLM_CONTEXTUAL_LOGIC_BINDING":"1","CPU_LLM_SEMANTIC_NODE":"1"}
SOURCE="Every applicant must do all of the following:\n- support the proposal\n- follow the policy."
Q="Must I support the proposal?"
A="I am an applicant."
DOC="public-p0001"

def row(doc,text):return dict(document_id=doc,chunk_text=text)
def verify(q,a,b,nlp=None):
    rows=[row(DOC,b)]
    graphs=[dict(document_id=DOC,source_sha256=sha256(b.encode()).hexdigest(),logical_compilation=source_compilation(b,nlp))]
    return rows,bind_compiled(rows,graphs,q,a,nlp=nlp,release="test",scope={"public-p"})

class StructuralCompilerTests(unittest.TestCase):
    def setUp(self):
        p=patch.dict(os.environ,FLAGS);p.start();self.addCleanup(p.stop)

    def test_list_complete_replay(self):
        compiled=source_compilation(SOURCE)
        self.assertEqual(len(compiled["rules"]),2,compiled)
        self.assertTrue(all(SOURCE[r["start"]:r["end"]]==r["quote"]==SOURCE for r in compiled["rules"]))
        rows,result=verify(Q,A,SOURCE)
        self.assertTrue(result["proof_verified"],result)
        wisdom=assess(dict(passages=rows),dict(status="candidate_ready",source_ids=[DOC],
            verifier_replayed_candidate=True,trace=dict(condition_binding=result)),question=Q,scenario=A,
            scope={"public-p"},request_id="test",release="test")
        self.assertEqual(wisdom["status"],"verified",wisdom)

    def test_list_atomic_fail_closed(self):
        for s in (SOURCE[:-1],SOURCE.replace("- follow","follow"),
                  SOURCE.replace("follow the policy","follow the policy or the rule"),
                  SOURCE.replace("follow the policy","imaginary action"),
                  SOURCE.replace("- follow","* follow"),SOURCE+"\nExtra sentence."):
            self.assertEqual(compile_rules(s),[],s)
            self.assertFalse(source_compilation(s)["rules"],s)
        with patch.dict(os.environ,{"CPU_LLM_SUN_STRUCTURAL_COMPILER":"0"}):
            self.assertEqual(compile_rules(SOURCE),[])

    def test_lineage_backward_scope_and_exact_current(self):
        anchor=row(DOC,"Every applicant must do all of the following:")
        item=row("public-p0002","- support the proposal")
        private=row("private-p0001","Private:")
        scope={"public-p"};calls=[]
        def load(ids):
            calls.append(ids);return [anchor,private]
        app=SimpleNamespace(index=SimpleNamespace(current_chunks_by_ids=load))
        rows,receipt=hydrate_section_candidates(app,[item],allowed=scope)
        self.assertEqual(calls,[[DOC]])
        self.assertEqual([r["document_id"] for r in rows],[item["document_id"],DOC])
        self.assertEqual(receipt["promotion"],"blocked")
        self.assertFalse(receipt["index_write"])
        o=observation(item["document_id"],item["chunk_text"],{DOC:anchor["chunk_text"]})
        self.assertEqual(o["candidate_parent"]["source_sha256"],sha256(anchor["chunk_text"].encode()).hexdigest())
        self.assertNotIn("candidate_parent",observation(item["document_id"],item["chunk_text"],{}))
        self.assertNotIn("candidate_parent",observation("public-p0002-v1",item["chunk_text"],{DOC:anchor["chunk_text"]}))
        app.index.current_chunks_by_ids=lambda ids:[row(DOC,"A complete sentence.")]
        self.assertEqual(hydrate_section_candidates(app,[item],allowed=scope)[0],[item])
        self.assertEqual(hydrate_section_candidates(app,[item],allowed=scope,as_of="past")[0],[item])

    def test_named_witness_and_proof(self):
        q="Is my friend Annita eligible?"
        a="My friend Annita is an applicant. My friend Annita is registered."
        b="Every applicant who is registered is eligible."
        req=compile_prompt(q,a)
        self.assertEqual(req["reference_binding"]["kind"],"explicit_named_subject")
        self.assertTrue(verify(q,a,b)[1]["proof_verified"])
        for invalid in (a.replace("Annita","Anita"),"My friend Annita is registered.",
                        a+" She is active.",a+" My friend Annita is a customer."):
            self.assertFalse(verify(q,invalid,b)[1]["proof_verified"],invalid)
        witness=identity_observations(q,"My friend Annita lives abroad. She is active.")
        self.assertEqual([w["kind"] for w in witness],["named_possessive_witness","named_possessive_witness","unresolved_pronoun"])
        self.assertTrue(all(not w["reasoning_admission"] for w in witness))

    def test_modal_separation(self):
        for surface,mode in (("would like to","desire"),("want to","desire"),("intend to","intention"),("plan to","intention")):
            atom=compile_atom("I "+surface+" support the proposal.",request=True)
            self.assertEqual(atom[4],"compositional:v1:"+mode)
            self.assertNotEqual(atom,compile_atom("I support the proposal.",request=True))
        self.assertIsNone(compile_atom("I would support the proposal.",request=True))
        with patch.dict(os.environ,{"CPU_LLM_SUN_STRUCTURAL_COMPILER":"0"}):
            self.assertIsNone(compile_atom("I would like to support the proposal.",request=True))

    @unittest.skipUnless(os.getenv("RESEARCH_SPACY_MODEL"),"native parser unavailable")
    def test_native_list_and_intention(self):
        import spacy
        nlp=spacy.load(os.environ["RESEARCH_SPACY_MODEL"])
        self.assertTrue(verify(Q,A,SOURCE,nlp)[1]["proof_verified"])
        self.assertEqual(compile_atom("I intend to support the proposal.",nlp,request=True)[4],"compositional:v1:intention")
        original="Every applicant must support the proposal"
        with patch.dict(os.environ,{"CPU_LLM_SUN_COMPLETE_SOURCE_CLAUSES":"1"}):
            compiled=source_compilation(original,nlp)
            self.assertEqual(len(compiled["rules"]),1,compiled)
            rule=compiled["rules"][0]
            self.assertEqual(rule["quote"],original)
            self.assertEqual(original[rule["start"]:rule["end"]],original)
            # A dangling preposition is not repaired by synthetic punctuation.
            incomplete=source_compilation(original+" for",nlp)
            self.assertFalse(incomplete["rules"],incomplete)
        with patch.dict(os.environ,{"CPU_LLM_SUN_COMPLETE_SOURCE_CLAUSES":"0"}):
            self.assertFalse(source_compilation(original,nlp)["rules"])

if __name__=="__main__":unittest.main()

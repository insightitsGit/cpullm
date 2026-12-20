"""Bounded executable extensions; proof replay and adversarial controls."""
import os
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from cpu_llm.logical_compiler import (compile_atom,compile_prompt,compile_rule,compile_rules,
    source_compilation,instantiate,_event,VAR,ACTOR)
from cpu_llm.logical_binding import bind_compiled
from cpu_llm.prism_wisdom import assess
from hashlib import sha256

FLAGS={"CPU_LLM_SUN_RELATION_COMPILER":"1","CPU_LLM_LOGICAL_COMPILER":"1",
       "CPU_LLM_COMPOSITIONAL_COMPILER":"1","CPU_LLM_SEMANTIC_NODE":"1"}

class RelationCompilerTests(unittest.TestCase):
    def setUp(self):
        p=patch.dict(os.environ,FLAGS);p.start();self.addCleanup(p.stop)

    def test_exact_guarded_policy_and_universal(self):
        q="Must I support the proposal?"
        scenario="I am an applicant."
        goal=compile_prompt(q,scenario)["goal"]
        self.assertEqual(goal[0],ACTOR)
        self.assertEqual(goal[4],"compositional:v1:necessity")
        for source in ("If you are an applicant, you must support the proposal.",
                       "You must support the proposal if you are an applicant.",
                       "Every applicant must support the proposal."):
            r=compile_rule(source)
            self.assertIsNotNone(r,source)
            self.assertEqual(r["premises"],[[VAR,"is_a","applicant",False,"asserted"]])
            self.assertEqual(list(instantiate(r,[ACTOR]))[0]["head"],goal)
        self.assertIsNone(compile_rule("You must support the proposal."))
        self.assertIsNone(compile_rule("If you are an applicant or a guest, you must support the proposal."))
        self.assertIsNone(compile_rule("Some applicant must support the proposal."))
        with patch.dict(os.environ,{"CPU_LLM_SUN_RELATION_COMPILER":"0"}):
            self.assertIsNone(compile_rule("Every applicant must support the proposal."))

    def test_guard_proof_and_wisdom_replay(self):
        q="Must I support the proposal?";scenario="I am an applicant."
        source="If you are an applicant, you must support the proposal."
        rows=[dict(document_id="public-p0001",chunk_text=source)]
        graphs=[dict(document_id="public-p0001",source_sha256=sha256(source.encode()).hexdigest(),
                     logical_compilation=source_compilation(source))]
        r=bind_compiled(rows,graphs,q,scenario,release="test",scope={"public-p"})
        self.assertTrue(r["proof_verified"],r)
        self.assertEqual(r["decision"],"yes")
        wrong=bind_compiled(rows,graphs,q,"I am a customer.",release="test",scope={"public-p"})
        self.assertEqual(wrong["status"],"verified_conditional")
        self.assertEqual(wrong["branches"][0]["sufficient_conditions"],[(ACTOR,"is_a","applicant",False,"asserted")])
        wisdom=assess(dict(passages=rows),dict(status="candidate_ready",source_ids=["public-p0001"],
            verifier_replayed_candidate=True,trace=dict(condition_binding=r)),question=q,scenario=scenario,
            scope={"public-p"},request_id="test",release="test")
        self.assertEqual(wisdom["status"],"verified",wisdom)

    def test_independent_conjunction_full_quote_replay(self):
        source="The glass is fragile and the window is closed."
        rules=compile_rules(source)
        self.assertEqual(len(rules),2)
        self.assertEqual({r["head"][2] for r in rules},{"fragile","closed"})
        compiled=source_compilation(source)
        self.assertEqual(len(compiled["rules"]),2)
        self.assertTrue(all(r["quote"]==source for r in compiled["rules"]))
        a=compile_prompt("Is the window closed?",source)
        self.assertEqual(len(a["assumptions"]),2)
        self.assertFalse(a["blocked"])
        for c in a["assumptions"]:self.assertEqual(source[c["start"]:c["end"]],c["text"])
        for text in ("The glass is fragile or the window is closed.","The glass is fragile and closed.",
                     "The glass is not fragile and the window is closed.",
                     "The glass is fragile and the window may be closed."):
            self.assertEqual(compile_rules(text),[],text)

    def test_question_context_only_complete_explicit_prefix(self):
        q="The glass is fragile. Is the window closed?"
        r=compile_prompt(q,"")
        self.assertIsNotNone(r["goal"])
        self.assertEqual(r["assumptions"][0]["origin"],"question_context")
        a=r["assumptions"][0];self.assertEqual(q[a["start"]:a["end"]],a["text"])
        for text in ("Is the glass fragile? Is the window closed?","Maybe the glass. Is the window closed?"):
            self.assertIsNone(compile_prompt(text,"")["goal"])

    def test_exact_modal_target_and_roles(self):
        class Token:
            def __init__(self,i,text,pos,dep,tag="",lemma=None):
                self.i,self.text,self.pos_,self.dep_,self.tag_,self.lemma_=i,text,pos,dep,tag,lemma or text
                self.children=[]
            @property
            def subtree(self):return [self]+[v for c in self.children for v in c.subtree]
        spec=[("I","PRON","nsubj"),("must","AUX","aux"),("pay","VERB","ROOT","VB"),
              ("a","DET","det"),("fee","NOUN","dobj","NN"),("for","ADP","prep"),("the","DET","det"),
              ("parcel","NOUN","pobj","NN"),(".","PUNCT","punct")]
        tokens=[Token(i,*x) for i,x in enumerate(spec)]
        for head,child in [(2,[0,1,4,5,8]),(4,[3]),(5,[7]),(7,[6])]:tokens[head].children=[tokens[j] for j in child]
        class Sent(list):pass
        sent=Sent(tokens);sent.root=tokens[2];sent.end=len(sent)
        nlp=lambda _:SimpleNamespace(sents=[sent])
        a=_event("I must pay a fee for the parcel.",nlp,action=True,request=True,modal_roles=True)
        self.assertIsNotNone(a)
        self.assertIn("@target:v1:indefinite:fee",a[2])
        self.assertIn('"for":"parcel"',a[2])
        # Noun attachment and action attachment are distinct, never flattened.
        tokens[2].children=[tokens[i] for i in [0,1,4,8]];tokens[4].children=[tokens[i] for i in [3,5]]
        b=_event("I must pay a fee for the parcel.",nlp,action=True,request=True,modal_roles=True)
        self.assertIn("@target-role:v1:",b[2]);self.assertNotEqual(a,b)
        self.assertIsNone(_event("I pay a fee for the parcel.",nlp,request=True))
        with patch.dict(os.environ,{"CPU_LLM_SUN_RELATION_COMPILER":"0"}):
            self.assertIsNone(_event("I must pay a fee for the parcel.",nlp,action=True,request=True,modal_roles=True))

    @unittest.skipUnless(os.getenv("RESEARCH_SPACY_MODEL"),"native dependency model unavailable")
    def test_native_parser_compiles_class_target_and_proves_guard(self):
        import spacy
        nlp=spacy.load(os.environ["RESEARCH_SPACY_MODEL"])
        q="Must I pay a fee?";scenario="I am an applicant."
        source="Every applicant must pay a fee."
        req=compile_prompt(q,scenario,nlp)
        self.assertEqual(req["goal"][2],"@target:v1:indefinite:fee",req)
        self.assertFalse(req["blocked"])
        rows=[dict(document_id="public-p0001",chunk_text=source)]
        graphs=[dict(document_id="public-p0001",source_sha256=sha256(source.encode()).hexdigest(),logical_compilation=source_compilation(source,nlp))]
        self.assertTrue(graphs[0]["logical_compilation"]["rules"],graphs)
        r=bind_compiled(rows,graphs,q,scenario,nlp=nlp,release="test",scope={"public-p"})
        self.assertTrue(r["proof_verified"],r)

    def test_source_missing_period_is_not_asserted(self):
        d={}
        self.assertIsNone(compile_rule("The window is closed",detail=d))
        self.assertEqual(d["reason"],"source_missing_terminal_period")
        self.assertEqual(source_compilation("The window is closed")["blocked"],1)

if __name__=="__main__":unittest.main()

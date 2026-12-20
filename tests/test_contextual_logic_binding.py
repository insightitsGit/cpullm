"""Actual A/B typed role bridge, existing verifier and scoped hop tests."""
import os
import unittest
from hashlib import sha256
from types import SimpleNamespace
from unittest.mock import patch
from cpu_llm.logical_compiler import compile_prompt,source_compilation
from cpu_llm.logical_binding import bind_compiled
from cpu_llm.semantic_hops import run_semantic_hops
from cpu_llm.prism_wisdom import assess
from cpu_llm.semantic_language_plan import build_language_plan
from cpu_llm.semantic_query_graph import prompt_graph

FLAGS={"CPU_LLM_CONTEXTUAL_LOGIC_BINDING":"1","CPU_LLM_SEMANTIC_NODE":"1",
       "CPU_LLM_LOGICAL_COMPILER":"1","CPU_LLM_SEMANTIC_CHAIN":"0",
       "CPU_LLM_KB_LEXICON_INDEX":"0"}
Q="Is my mother eligible?"
A="My mother is an applicant. My mother is registered."
B="Every applicant who is registered is eligible."
DOC="public-p0001"

def row(doc,text):return dict(document_id=doc,chunk_text=text)
def stored(rows):
    return [dict(document_id=r["document_id"],source_sha256=sha256(r["chunk_text"].encode()).hexdigest(),
                 logical_compilation=source_compilation(r["chunk_text"])) for r in rows]

def verify(q=Q,a=A,b=B,rows=None,scope=None,graphs=None):
    rows=[row(DOC,b)] if rows is None else rows
    return bind_compiled(rows,stored(rows) if graphs is None else graphs,q,a,release="test",
                         scope={"public-p"} if scope is None else scope)

class ContextualLogicTests(unittest.TestCase):
    def setUp(self):
        flags=patch.dict(os.environ,FLAGS)
        flags.start();self.addCleanup(flags.stop)

    def test_exact_a_and_b_role_replay(self):
        req=compile_prompt(Q,A)
        self.assertEqual(req["goal"],("@request:family:mother","has_state","eligible",False,"asserted"))
        ref=req["reference_binding"]
        span=ref["query_span"]
        self.assertEqual(Q[span["start"]:span["end"]],"my mother")
        self.assertEqual(A[ref["type_witnesses"][0]["start"]:ref["type_witnesses"][0]["end"]],"My mother is an applicant.")
        plan=build_language_plan(Q,A,prompt_graph(Q,A),[],[],scope={DOC})
        self.assertEqual(plan["reference_binding"],ref)
        r=verify()
        self.assertTrue(r["proof_verified"],r)
        self.assertEqual(r["decision"],"yes")
        self.assertTrue(r["conditional_on_user_scenario"])
        match=r["logical_compiler"]["contextual_role_binding"]["matches"][0]
        self.assertEqual(match["source"]["quote"],B)
        self.assertEqual(match["role_atom"],["@request:family:mother","is_a","applicant",False,"asserted"])
        self.assertFalse(match["reasoning_admission"])
        self.assertEqual(r["proof"][0]["source"]["quote"],B)
        self.assertFalse(r["index_write"])

    def test_wrong_role_or_ground_identity_is_not_binding(self):
        for b in ("Every customer who is registered is eligible.","The applicant is eligible.",
                  "If a customer is registered, that customer is eligible."):
            with self.subTest(b=b):
                r=verify(b=b)
                self.assertEqual(r["status"],"unresolved_contextual_role",r)
                self.assertFalse(r["proof_verified"])
                self.assertEqual(r["contextual_search_targets"][0]["query"],"applicant eligible")

    def test_scope_and_tamper(self):
        self.assertFalse(verify(scope={"private-p"})["proof_verified"])
        rows=[row(DOC,B)];graphs=stored(rows)
        graphs[0]["logical_compilation"]["rules"][0]["rule"]["premises"]=[]
        self.assertEqual(verify(rows=rows,graphs=graphs)["status"],"unresolved_source_language")

    def test_ambiguity_and_absent_type(self):
        for a in ("", "My mother is registered.", "My father is an applicant.",
                  A+" My father is registered.",A+" She is active.",A+" My mother is not an applicant.",
                  "My mother is an applicant or a customer."):
            with self.subTest(a=a):
                self.assertIsNone(compile_prompt(Q,a)["goal"])
                self.assertFalse(verify(a=a)["proof_verified"])
        self.assertFalse(verify(q="Is my brother eligible?",a="My brother is an applicant.")["proof_verified"])

    def test_negative_conflict_conditional_and_wisdom(self):
        r=verify(b="Every applicant who is registered is not eligible.")
        self.assertEqual(r["decision"],"no")
        conflict=verify(b=B+" Every applicant who is registered is not eligible.")
        self.assertEqual(conflict["status"],"conflicting")
        conditional=verify(a="My mother is an applicant.")
        self.assertEqual(conditional["status"],"verified_conditional")
        r=verify()
        wisdom=assess(dict(passages=[row(DOC,B)]),dict(status="candidate_ready",
                     source_ids=[DOC],verifier_replayed_candidate=True,trace=dict(condition_binding=r)),
                     question=Q,scenario=A,scope={DOC},request_id="test",release="test")
        self.assertEqual(wisdom["status"],"verified",wisdom)
        self.assertIsNone(wisdom["rendered_text"]) # internal role IDs stay structured only

    def test_source_quantifier_does_not_weaken_scope(self):
        for b in ("Every applicant who is registered or active is eligible.",
                  "Every applicant who is registered is eligible unless the permit is expired.",
                  "Some applicant who is registered is eligible."):
            self.assertFalse(source_compilation(b)["rules"],b)
        with patch.dict(os.environ,{FLAGS_KEY:"0"}):
            self.assertIsNone(compile_prompt(Q,A)["goal"])
            self.assertFalse(source_compilation(B)["rules"])

    def test_existing_hop_replays_after_contextual_rule_retrieval(self):
        seed=row(DOC,"The applicant is eligible.")
        new=row("public-p0002",B)
        first=verify(rows=[seed])
        calls=[]
        def search(q,scope,top_k,as_of):
            calls.append(q)
            return [new,row("private-p0001",B)]
        graph=SimpleNamespace(semantic_for_documents=lambda rows,allowed:stored(rows),semantic_parser=lambda:None)
        app=SimpleNamespace(foundation=SimpleNamespace(release="test",rule_candidates=lambda *args,**kwargs:[]),knowledge_graph=graph,
                            index=SimpleNamespace(search_allowed=search,intent_for=lambda q:{}),
                            guard=SimpleNamespace(check=lambda q:SimpleNamespace(decision="allow")))
        rows,receipt=run_semantic_hops(app,Q,A,[seed],{},first,allowed={"public-p"},expand=lambda app,q,rows,**kw:rows)
        self.assertEqual(calls,["applicant eligible"])
        self.assertEqual(receipt["status"],"verified_shadow_candidate",receipt)
        self.assertEqual(receipt["proof"]["decision"],"yes")
        self.assertEqual({r["document_id"] for r in rows},{DOC,new["document_id"]})
        self.assertEqual(receipt["rounds"][0]["task"]["kind"],"contextual_role_binding")

FLAGS_KEY="CPU_LLM_CONTEXTUAL_LOGIC_BINDING"
if __name__=="__main__":unittest.main()

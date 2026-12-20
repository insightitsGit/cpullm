"""Request-local identity is not source evidence or global coreference."""
import json
import os
import unittest
from unittest.mock import patch
from cpu_llm.logical_compiler import compile_prompt,source_compilation
from cpu_llm.logical_binding import bind_compiled
from cpu_llm.prism_wisdom import assess
from cpu_llm.semantic_blueprint import text_hash
from cpu_llm.semantic_blueprint_references import _recipient_atom,_RECIPIENT

FLAGS={k:"1" for k in ("CPU_LLM_SUN_BLUEPRINT_REFERENCES","CPU_LLM_SUN_BLUEPRINT",
    "CPU_LLM_LOGICAL_COMPILER","CPU_LLM_SUN_RELATION_COMPILER","CPU_LLM_COMPOSITIONAL_COMPILER",
    "CPU_LLM_SUN_STRUCTURAL_COMPILER","CPU_LLM_SEMANTIC_NODE","CPU_LLM_CONTEXTUAL_LOGIC_BINDING")}
Q="Is she eligible?"
A="My mother is an applicant. She is registered."
B="Every applicant who is registered is eligible."

class BlueprintReferenceTests(unittest.TestCase):
    def setUp(self):
        p=patch.dict(os.environ,FLAGS);p.start();self.addCleanup(p.stop)

    def proof(self,scenario=A,nlp=None):
        rows=[dict(document_id="public-p0001",chunk_text=B)]
        graphs=[dict(document_id="public-p0001",source_sha256=text_hash(B),logical_compilation=source_compilation(B,nlp))]
        r=bind_compiled(rows,graphs,Q,scenario,release="test",scope={"public-p"},nlp=nlp)
        self.assertTrue(r["proof_verified"],r)
        self.assertEqual(r["decision"],"yes")
        w=assess(dict(passages=rows),dict(status="candidate_ready",source_ids=["public-p0001"],
            verifier_replayed_candidate=True,trace=dict(condition_binding=r)),question=Q,scenario=scenario,
            scope={"public-p"},request_id="test",release="test",nlp=nlp)
        self.assertEqual(w["status"],"verified",w)

    def test_local_subject_proof_and_spans(self):
        self.proof()
        r=compile_prompt(Q,A)
        self.assertEqual(r["goal"][0],"@request:family:mother")
        self.assertEqual(len(r["assumptions"]),2)
        b=r["reference_binding"]
        self.assertFalse(b["index_write"])
        for x in b["reference_bindings"]:
            s=x["span"];text=Q if x["origin"]=="question" else A
            self.assertEqual(text[s["start"]:s["end"]],s["text"])

    def test_named_declaration(self):
        a="My friend Annita is an applicant. She refers to my friend Annita. She is registered."
        self.proof(a)
        r=compile_prompt(Q,a)
        self.assertTrue(r["goal"][0].startswith("@request:person:friend:"))
        self.assertEqual(len(r["assumptions"]),2)
        self.assertFalse(r["reference_binding"]["declarations"][0]["reasoning_admission"])

    def test_reject_ambiguous_or_incomplete(self):
        for a in ("My friend Annita is an applicant. She is registered.",
                  "My father is an applicant. She is registered.",
                  "My mother is an applicant. My sister is an applicant. She is registered.",
                  "My mother is an applicant. She refers to my sister. She is registered.",
                  "My mother is an applicant. She is registered. It is valid.",
                  "My mother is an applicant. She is registered. She is not registered.",
                  "My mother is registered. She is eligible."):
            r=compile_prompt(Q,a)
            self.assertNotEqual(r["status"],"ground_ready",(a,r))
        with patch.dict(os.environ,{"CPU_LLM_SUN_BLUEPRINT_REFERENCES":"0"}):
            self.assertNotEqual(compile_prompt(Q,A)["status"],"ground_ready")
        self.assertGreater(source_compilation("She is registered.")["blocked"],0)

    def test_recipient_requires_exact_role(self):
        t="I intend to send her the parcel."
        m=_RECIPIENT.search(t)
        def compiler(text,nlp,request):
            self.assertEqual(text,"I intend to send the contextual referent the parcel.")
            return ("@request:individual","event:send:action",'@roles:v1:{"item":"parcel","recipient":"contextual referent"}',False,"compositional:v1:intent")
        a=_recipient_atom(t,m,"@request:family:mother",compiler,None)
        self.assertEqual(json.loads(a[2][10:])["recipient"],"@request:family:mother")
        self.assertEqual(a[4],"compositional:v1:intent")
        def wrong(*args,**kwargs):
            return ("@request:individual","event:send:action",'@roles:v1:{"item":"contextual referent"}',False,"compositional:v1:intent")
        self.assertIsNone(_recipient_atom(t,m,"@request:family:mother",wrong,None))

    @unittest.skipUnless(os.getenv("RESEARCH_SPACY_MODEL"),"native parser unavailable")
    def test_native_subject_and_recipient(self):
        import spacy
        nlp=spacy.load(os.environ["RESEARCH_SPACY_MODEL"])
        self.proof(nlp=nlp)
        a="My mother is an applicant. I intend to send her the parcel."
        r=compile_prompt("Is the parcel fragile?",a,nlp)
        self.assertEqual(r["status"],"ground_ready",r)
        self.assertEqual(r["reference_binding"]["reference_bindings"][0]["role"],"recipient")
        atom=r["assumptions"][1]["atom"]
        self.assertEqual(json.loads(atom[2][10:])["recipient"],"@request:family:mother")
        self.assertNotEqual(atom[4],"asserted")
        from cpu_llm.logical_compiler import compile_atom,_compile_local_dative
        original="I intend to send her the parcel."
        self.assertIsNone(compile_atom(original,nlp,request=True))
        self.assertIsNone(_compile_local_dative(original,nlp,(0,1)))
        self.assertIsNone(_compile_local_dative("I intend to send the parcel to her.",nlp,(31,34)))
        self.assertNotEqual(compile_prompt("Is the parcel fragile?",a.replace("the parcel.","the parcel from Germany."),nlp)["status"],"ground_ready")

if __name__=="__main__":unittest.main()

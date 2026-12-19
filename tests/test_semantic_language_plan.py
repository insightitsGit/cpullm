import unittest
from hashlib import sha256
from cpu_llm.semantic_language_plan import build_language_plan,replay_separable_goals
from cpu_llm.semantic_hops import run_semantic_hops
from cpu_llm.foundation_store import bundled_foundation
from types import SimpleNamespace
from unittest.mock import Mock


def dictionary(text):
    phrase="claim back"
    i=text.casefold().find(phrase)
    return dict(version="mock-v3",status="guarded",phrase_masks=[] if i<0 else [
        dict(id="claim-back",sense="seek a refund or recovery",text=text[i:i+len(phrase)],start=i,end=i+len(phrase))])


def plan(q,*,frames=(),stored=(),rows=(),compiler=lambda q:None):
    return build_language_plan(q,"",{"frames":frames},stored,rows,scope={"public-p"},
                               interpret=dictionary,compile_leaf=compiler)


class LanguagePlanTests(unittest.TestCase):
    def test_phrase_and_possessive_remain_candidates(self):
        q="Can my sister claim back the fee?"
        p=plan(q)
        self.assertEqual(p["references"][0]["relation"],"sister_of")
        self.assertEqual(p["lexicon"]["phrase_masks"][0]["id"],"claim-back")
        self.assertIn("seek a refund or recovery",p["search_targets"][0]["query"])
        self.assertFalse(p["reasoning_admission"])
        self.assertFalse(p["replayable"])
        self.assertIsNone(p["leaves"][0]["atom"])

    def test_conditional_never_asserts_condition(self):
        p=plan("Do I pay the fee if I cancel the order?",
               compiler=lambda q:("actor","pay","fee",False,"asserted"))
        self.assertEqual(p["grammar"],"conditional")
        self.assertEqual(p["condition"]["status"],"hypothetical_not_asserted")
        self.assertFalse(p["replayable"])
        self.assertFalse(p["leaves"][0]["reasoning_admission"])

    def test_explicit_conjunction_replays_independently_not_parent(self):
        p=plan("Is the applicant eligible and is the applicant registered?",
               compiler=lambda q:("applicant","has_state",q.split()[-1].strip("?"),False,"asserted"))
        self.assertTrue(p["replayable"])
        check=Mock(side_effect=[dict(status="verified_under_assumptions",proof_verified=True,decision="yes"),
                                dict(status="unresolved")])
        r=replay_separable_goals(p,[],[],"",release="v",scope={"public-p"},nlp=None,verify=check)
        self.assertEqual(check.call_count,2)
        self.assertTrue(r[0]["proof_verified"])
        self.assertFalse(r[1]["proof_verified"])
        self.assertTrue(all(x["promotion"]=="blocked" for x in r))

    def test_shared_auxiliary_is_not_copied(self):
        q="Can I file the application and request reimbursement?"
        frames=[dict(origin="query_goal",predicate_start=q.index("file"),predicate_end=q.index("file")+4,
                     predicate="file",representation="dependency_candidate",roles=[]),
                dict(origin="query_goal",predicate_start=q.index("request"),predicate_end=q.index("request")+7,
                     predicate="request",representation="dependency_candidate",roles=[])]
        p=plan(q,frames=frames,compiler=lambda q:self.fail("must not compile ambiguous fragments"))
        self.assertEqual(p["grammar"],"conjunction_candidate")
        self.assertEqual(len(p["leaves"]),2)
        self.assertFalse(p["replayable"])

    def test_discourse_reference_and_nonasserted_lead(self):
        q="I want to change the account. Is this allowed?"
        p=plan(q,compiler=lambda q:self.fail("unresolved discourse"))
        self.assertEqual(p["references"][0]["kind"],"discourse_event")
        self.assertTrue(p["context"])
        self.assertFalse(p["replayable"])

    def test_source_masks_exact_scope_and_hash(self):
        text="You can claim back the fee."
        rows=[dict(document_id="public-p0001",chunk_text=text),dict(document_id="private-p0001",chunk_text=text)]
        stored=[dict(document_id=r["document_id"],source_sha256=sha256(text.encode()).hexdigest()) for r in rows]
        stored.append(dict(document_id="public-p0001",source_sha256="wrong"))
        p=plan("Can I claim back the fee?",rows=rows,stored=stored)
        self.assertEqual([s["document_id"] for s in p["source_annotations"]],["public-p0001"])
        self.assertFalse(p["index_write"])

    def test_language_search_precedes_advisory_foundation(self):
        calls=[]
        app=SimpleNamespace(foundation=bundled_foundation(),index=SimpleNamespace(
            search_allowed=lambda q,*a,**kw:calls.append(q) or [],intent_for=lambda q:{}),
            guard=SimpleNamespace(check=lambda q:SimpleNamespace(decision="allow")),
            knowledge_graph=SimpleNamespace(semantic_for_documents=lambda *a,**kw:[]))
        q="Can I claim back the fee?"
        p=plan(q)
        root=dict(query_frames=[dict(concept_candidates=[dict(id="impact")])])
        run_semantic_hops(app,q,"",[],root,{},allowed={"public-p"},
                          expand=lambda app,q,rows,**kw:rows,language_plan=p)
        self.assertIn("seek a refund or recovery",calls[0])
        self.assertLessEqual(len(calls),4)


if __name__=="__main__":
    unittest.main()

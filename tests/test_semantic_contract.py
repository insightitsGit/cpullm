"""Contract safety and cross-component integration without an external parser."""
import copy
import os
import unittest
from hashlib import sha256
from unittest.mock import patch
from cpu_llm.semantic_contract import build,validate,compiler_handoff,_digest
from cpu_llm.semantic_query_graph import source_graph,prompt_graph
from cpu_llm.logical_binding import bind_compiled


def span(text,value,**kw):
    a=text.index(value);return dict(start=a,end=a+len(value),text=value,**kw)


def frame(text,verb,lemma,origin,roles,dep="ROOT",qualifiers=()):
    a=text.index(verb)
    return dict(text=text,start=0,end=len(text),predicate=lemma,predicate_start=a,predicate_end=a+len(verb),
                predicate_dependency=dep,predicate_pos="VERB",origin=origin,representation="dependency_candidate",
                roles=[span(text,v,role=k) for k,v in roles],qualifiers=[span(text,v,dependency=k) for k,v in qualifiers],
                modality="unresolved",polarity="unresolved",reasoning_admission=False)


def graph(doc,text,frames):
    return dict(document_id=doc,source_sha256=sha256(text.encode()).hexdigest(),frames=frames)


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.q="Can my mother claim back the VAT paid on the mobility vehicle?"
        self.s="I purchased a vehicle for my mother."
        self.b="You pay a reduced rate of VAT."
        self.doc="public-p0001"
        self.rows=[dict(document_id=self.doc,chunk_text=self.b)]
        self.g=[graph(self.doc,self.b,[frame(self.b,"pay","pay","source_candidate",[("nsubj","You"),("dobj","a reduced rate")]),
                                      frame(self.b,"reduced","reduce","source_candidate",[],dep="amod")])]
        self.sem=dict(frames=[frame(self.q,"claim","claim","query_goal",[("nsubj","my mother"),("prt","back"),("dobj","the VAT")],qualifiers=[("aux","Can")]),
                              frame(self.q,"paid","pay","query_goal",[("prep:on","the mobility vehicle")],dep="acl"),
                              frame(self.s,"purchased","purchase","user_assumption",[("nsubj","I"),("dobj","a vehicle"),("prep:for","my mother")])])
        self.lang={"references":[span(self.q,"my mother",kind="explicit_possessive",relation="mother_of",anchor="request_speaker")]}
        self.qual=[dict(document_id=self.doc,source_sha256=sha256(self.b.encode()).hexdigest(),start=0,end=len(self.b),quote=self.b,
                        predicate="reduces",predicate_surface="reduced",subject="You pay a")]
    def make(self,**kw):
        return build(self.q,self.s,self.sem,kw.get("graphs",self.g),kw.get("rows",self.rows),scope={"public-p"},language=self.lang,qualified=self.qual)
    def test_consumes_goal_not_embedded_event(self):
        c=self.make()
        self.assertTrue(validate(c,self.q,self.s,self.rows,{"public-p"}))
        self.assertEqual(c["group_a"]["goals"][0]["predicate"],"claim")
        self.assertEqual(len(c["group_a"]["scenario_frames"]),1)
        self.assertEqual(len(c["group_a"]["references"][0]["scenario_mentions"]),1)
        self.assertTrue(any("request refund" in t["query"] for t in c["search_targets"]))
        self.assertTrue(all("mobility vehicle" in t["query"] for t in c["search_targets"]))
        self.assertFalse(any(t["query"].startswith("pay ") for t in c["search_targets"]))
        self.assertEqual(c["group_b"][0]["qualified_audit"][0]["status"],"rejected_predicate_attachment")
        self.assertEqual(c["contract_sha256"],self.make()["contract_sha256"])
    def test_scope_and_stale(self):
        private="private-p0001"
        r=[*self.rows,dict(document_id=private,chunk_text="Secret")]
        g=[*self.g,graph(private,"Secret",[])]
        c=self.make(rows=r,graphs=g)
        self.assertEqual([x["document_id"] for x in c["group_b"]],[self.doc])
        self.assertFalse(validate(c,self.q,self.s,[dict(document_id=self.doc,chunk_text="changed")],{"public-p"}))
        self.assertFalse(validate(c,self.q+"!",self.s,r,{"public-p"}))
        self.assertFalse(validate(c,self.q,self.s,r,set()))
        # Even a recomputed digest cannot license an unrelated retrieval target.
        c["search_targets"][0]["query"]="unrelated private text"
        c["contract_sha256"]=_digest({k:v for k,v in c.items() if k!="contract_sha256"})
        self.assertFalse(validate(c,self.q,self.s,r,{"public-p"}))
    def test_compiler_handoff_remains_non_authoritative(self):
        c=self.make()
        h=compiler_handoff(c,dict(goal=None,assumptions=[],blocked=[{}]),self.q,self.s,self.rows,{"public-p"})
        self.assertEqual(h["status"],"existing_compiler_replayed")
        self.assertFalse(h["compiled_goal"])
        self.assertFalse(h["reasoning_admission"])
        self.assertEqual(h["observed_goals"],1)
    def test_wisdom_advisory_only(self):
        from cpu_llm.prism_wisdom import assess
        c=self.make()
        validated=dict(status="candidate_ready",source_ids=[self.doc],trace=dict(semantic_contract=c))
        out=assess(dict(passages=self.rows),validated,question=self.q,scenario=self.s,scope={"public-p"},
                   request_id="test",release="test")
        self.assertEqual(out["status"],"unknown")
        self.assertTrue(any("request refund" in t["query"] for t in out["research_tasks"]))
        self.assertIsNone(out["rendered_text"])
        c["search_targets"][0]["query"]="fabrication"
        out=assess(dict(passages=self.rows),validated,question=self.q,scenario=self.s,scope={"public-p"},
                   request_id="test",release="test")
        self.assertFalse(out["research_tasks"])

    def test_existing_verifier_real_control(self):
        q="Is my mother eligible?"
        s="My mother is an applicant. My mother is registered."
        source="Every applicant who is registered is eligible."
        rows=[dict(document_id=self.doc,chunk_text=source)]
        with patch.dict(os.environ,{"CPU_LLM_LOGICAL_COMPILER":"1","CPU_LLM_SEMANTIC_QUERY_GRAPH":"1","CPU_LLM_CONTEXTUAL_LOGIC_BINDING":"1","CPU_LLM_SEMANTIC_NODE":"1"}):
            stored=[dict(source_graph(source),document_id=self.doc)]
            c=build(q,s,prompt_graph(q,s),stored,rows,scope={"public-p"})
            a=bind_compiled(rows,stored,q,s,release="test",scope={"public-p"})
            b=bind_compiled(rows,stored,q,s,release="test",scope={"public-p"},semantic_contract=c)
        self.assertEqual(a["proof_verified"],b["proof_verified"])
        self.assertEqual(a.get("decision"),b.get("decision"))
        self.assertTrue(b["proof_verified"])
        self.assertEqual(b["logical_compiler"]["semantic_contract_handoff"]["status"],"existing_compiler_replayed")


if __name__=="__main__":unittest.main()

"""Explicit counted source compositions: complete evidence or abstention."""
import copy
import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from cpu_llm.semantic_blueprint_composition import discover,checked_group
from cpu_llm.logical_compiler import source_compilation
from cpu_llm.logical_binding import bind_compiled
from cpu_llm.prism_wisdom import assess
from cpu_llm.semantic_blueprint import text_hash
from cpu_llm.semantic_section_scope import hydrate_section_candidates

FLAGS={"CPU_LLM_SUN_BLUEPRINT_COMPOSITION":"1","CPU_LLM_SUN_BLUEPRINT":"1",
       "CPU_LLM_LOGICAL_COMPILER":"1","CPU_LLM_SUN_STRUCTURAL_COMPILER":"1",
       "CPU_LLM_SUN_RELATION_COMPILER":"1","CPU_LLM_COMPOSITIONAL_COMPILER":"1",
       "CPU_LLM_SEMANTIC_NODE":"1"}
CHUNKS=[("public-p0001","Every applicant must do all of the following two things:"),
        ("public-p0002","- support the proposal"),("public-p0003","- follow the policy.")]
Q="Must I support the proposal?"
A="I am an applicant."

def make(chunks=CHUNKS,nlp=None):
    groups=discover(chunks)
    rows=[dict(document_id=d,chunk_text=t) for d,t in chunks]
    stored=[dict(document_id=d,source_sha256=text_hash(t),logical_compilation=source_compilation(t,nlp),
                 **({"structural_group":groups[d]} if d in groups else {})) for d,t in chunks]
    return rows,stored

def verify(rows,graphs,nlp=None,scope=None):
    return bind_compiled(rows,graphs,Q,A,release="test",scope={"public-p"} if scope is None else scope,nlp=nlp)

def wisdom(rows,r,nlp=None):
    return assess(dict(passages=rows),dict(status="candidate_ready",source_ids=[x["document_id"] for x in rows],
                 verifier_replayed_candidate=True,trace=dict(condition_binding=r)),question=Q,scenario=A,
                 scope={"public-p"},request_id="test",release="test",nlp=nlp)

class BlueprintCompositionTests(unittest.TestCase):
    def setUp(self):
        f=patch.dict(os.environ,FLAGS);f.start();self.addCleanup(f.stop)

    def test_full_group_proof_and_wisdom(self):
        rows,graphs=make()
        r=verify(rows,graphs)
        self.assertTrue(r["proof_verified"],r)
        self.assertEqual(r["decision"],"yes")
        self.assertEqual(r["logical_compiler"]["structural_groups_replayed"],1)
        self.assertEqual(r["logical_compiler"]["source_rules"],2)
        self.assertEqual([s["quote"] for s in r["evidence"][0]["structural_group"]["spans"]],[t for _,t in CHUNKS])
        self.assertEqual(wisdom(rows,r)["status"],"verified")
        tampered=copy.deepcopy(r)
        tampered["evidence"][0]["structural_group"]["spans"][1]["quote"]="fake."
        self.assertEqual(wisdom(rows,tampered)["status"],"incomplete")
        from cpu_llm.semantic_understanding_node import _proof_evidence_ok
        self.assertTrue(_proof_evidence_ok(r["evidence"],dict(CHUNKS)))
        self.assertFalse(_proof_evidence_ok(tampered["evidence"],dict(CHUNKS)))

    def test_reject_partial_stale_private_and_unmarked(self):
        rows,graphs=make()
        self.assertFalse(verify(rows[:-1],graphs)["proof_verified"])
        self.assertFalse(verify(rows,graphs[:-1])["proof_verified"])
        self.assertFalse(verify(rows,graphs,scope={"public-p0001","public-p0002"})["proof_verified"])
        changed=copy.deepcopy(rows);changed[1]["chunk_text"]="- contradict the proposal"
        self.assertFalse(verify(changed,graphs)["proof_verified"])
        changed=copy.deepcopy(graphs);changed[1].pop("structural_group")
        self.assertFalse(verify(rows,changed)["proof_verified"])
        changed=copy.deepcopy(graphs);changed[1]["logical_compilation"]["blocked"]=0
        self.assertFalse(verify(rows,changed)["proof_verified"])
        for chunks in ([CHUNKS[0],CHUNKS[2]],
                       [CHUNKS[0],(CHUNKS[1][0],"support the proposal"),CHUNKS[2]],
                       [CHUNKS[0],CHUNKS[1],("private-p0003",CHUNKS[2][1])],
                       [CHUNKS[0],CHUNKS[1],(CHUNKS[2][0],"- follow the policy or the rule.")],
                       [CHUNKS[0],CHUNKS[1],CHUNKS[2],("public-p0004","- support the rule.")],
                       [(CHUNKS[0][0],CHUNKS[0][1].replace("two things","three things")),CHUNKS[1],CHUNKS[2]]):
            r,g=make(chunks)
            self.assertFalse(verify(r,g)["proof_verified"],chunks)
        with patch.dict(os.environ,{"CPU_LLM_SUN_BLUEPRINT_COMPOSITION":"0"}):
            self.assertFalse(verify(rows,graphs)["proof_verified"])

    def test_count_drives_bounded_hydration(self):
        chunks=[("public-p0001","Every applicant must do all of the following four things:"),
                ("public-p0002","- support the proposal"),("public-p0003","- follow the policy"),
                ("public-p0004","- prevent the collision"),("public-p0005","- enable the process.")]
        rows,_=make(chunks);calls=[]
        def load(ids):
            calls.append(ids);return rows[1:]
        app=SimpleNamespace(index=SimpleNamespace(current_chunks_by_ids=load))
        current,r=hydrate_section_candidates(app,rows[:1],allowed={"public-p"})
        self.assertEqual(current[0],rows[0])
        self.assertEqual([x["document_id"] for x in current],[d for d,_ in chunks])
        self.assertEqual(len(calls[0]),4)
        self.assertEqual(r["promotion"],"blocked")
        self.assertFalse(r["index_write"])

    def test_shared_subject_coordination(self):
        from cpu_llm.logical_compiler import compile_prompt,compile_rules
        sentence="The applicant is registered and is eligible."
        rules=compile_rules(sentence)
        self.assertEqual(len(rules),2,rules)
        self.assertEqual({r["head"][2] for r in rules},{"registered","eligible"})
        request=compile_prompt("Is the applicant eligible?",sentence)
        self.assertEqual(len(request["assumptions"]),2)
        self.assertTrue(all(sentence[c["start"]:c["end"]]==sentence for c in request["assumptions"]))
        for malformed in ("The applicant is registered and eligible.","The applicant is registered or is eligible.",
                          "The applicant is registered and is not eligible.","The applicant is registered and may be eligible.",
                          "The applicant is registered and is eligible if the permit is valid."):
            self.assertEqual(compile_rules(malformed),[],malformed)
        with patch.dict(os.environ,{"CPU_LLM_SUN_BLUEPRINT_COMPOSITION":"0"}):
            self.assertEqual(compile_rules(sentence),[])

    @unittest.skipUnless(os.getenv("RESEARCH_SPACY_MODEL"),"native parser unavailable")
    def test_native_multi_span_replay(self):
        import spacy
        nlp=spacy.load(os.environ["RESEARCH_SPACY_MODEL"])
        rows,graphs=make(nlp=nlp)
        r=verify(rows,graphs,nlp=nlp)
        self.assertTrue(r["proof_verified"],r)
        self.assertEqual(wisdom(rows,r,nlp)["status"],"verified")
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from cpu_llm.knowledge_graph import KnowledgeGraph
        from cpu_llm.foundation_store import bundled_foundation
        with TemporaryDirectory() as tmp,patch.dict(os.environ,{"CPU_LLM_SEMANTIC_QUERY_GRAPH":"1","RESEARCH_SPACY_MODEL":""}):
            g=KnowledgeGraph(Path(tmp)/"graph.db",foundation=bundled_foundation(),model_version="test")
            g._semantic_nlp=nlp
            g.replace(CHUNKS)
            stored=g.semantic_for_documents(rows,allowed={"public-p"})
            self.assertTrue(all(x["structural_group"]["count"]==2 for x in stored))
            self.assertTrue(verify(rows,stored,nlp)["proof_verified"])
            changed=copy.deepcopy(rows)
            changed[-1]["chunk_text"]="- follow the rule."
            g.replace([(changed[-1]["document_id"],changed[-1]["chunk_text"])])
            self.assertFalse(verify(changed,g.semantic_for_documents(changed,allowed={"public-p"}),nlp)["proof_verified"])

if __name__=="__main__":unittest.main()

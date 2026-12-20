"""Blueprint projection, persisted candidate retrieval and real proof replay."""
import copy
import os
import sqlite3
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from cpu_llm.foundation_store import bundled_foundation
from cpu_llm.semantic_blueprint import project,align,lookup_targets,text_hash
from cpu_llm.semantic_blueprint_index import ensure,insert,lookup
from cpu_llm.semantic_contract import build,validate,_digest
from cpu_llm.logical_compiler import compile_atom,compile_prompt,source_compilation
from cpu_llm.logical_binding import bind_compiled
from cpu_llm.prism_wisdom import assess

FLAGS={"CPU_LLM_SUN_BLUEPRINT":"1","CPU_LLM_LOGICAL_COMPILER":"1",
       "CPU_LLM_SEMANTIC_NODE":"1","CPU_LLM_CONTEXTUAL_LOGIC_BINDING":"1",
       "CPU_LLM_STIR_CONTRACT":"1","CPU_LLM_SUN_STRUCTURAL_COMPILER":"1",
       "CPU_LLM_COMPOSITIONAL_COMPILER":"1"}

def frame(text,verb,lemma,origin,roles,dep="ROOT"):
    a=text.index(verb)
    def span(role,value):
        i=text.index(value);return dict(role=role,text=value,start=i,end=i+len(value))
    return dict(text=text,start=0,end=len(text),predicate=lemma,predicate_start=a,predicate_end=a+len(verb),
                predicate_dependency=dep,predicate_pos="VERB",origin=origin,representation="dependency_candidate",
                roles=[span(k,v) for k,v in roles],qualifiers=[],modality="unresolved",polarity="unresolved",reasoning_admission=False)

def residence(text,verb,subject,country,origin):
    return frame(text,verb,"reside" if verb.startswith("reside") else "live",origin,[("nsubj",subject),("prep:in",country)])

def row(doc,text):return dict(document_id=doc,chunk_text=text)
def graph(doc,text,frames):return dict(document_id=doc,source_sha256=text_hash(text),frames=frames)

class BlueprintTests(unittest.TestCase):
    def setUp(self):
        p=patch.dict(os.environ,FLAGS);p.start();self.addCleanup(p.stop)
        self.store=bundled_foundation()
        self.q="Does my mother reside in Germany?"
        self.qf=residence(self.q,"reside","my mother","Germany","query_goal")
        self.b="The applicant lives in Germany."
        self.bf=residence(self.b,"lives","The applicant","Germany","source_candidate")
    def projection(self,text,f,origin):return project(text,[f],origin,self.store)
    def test_pattern_same_identity_distinct(self):
        a=self.projection(self.q,self.qf,"query_goal")["occurrences"][0]
        b=self.projection(self.b,self.bf,"source_candidate")["occurrences"][0]
        self.assertEqual(a["signature"],b["signature"])
        self.assertNotEqual(a["occurrence_id"],b["occurrence_id"])
        self.assertEqual(a["shape"]["predicate"],"lives_in")
        self.assertEqual(a["shape"]["slots"],[dict(role="location",types=["country"]),dict(role="resident",types=["person"])])
        m=align([a],[("public-p0001",b)])[0]
        self.assertEqual(m["exact_surface_slots"],["location"])
        self.assertFalse(m["identity_merged"])
        self.assertFalse(m["reasoning_admission"])
        self.assertEqual(self.projection(self.q,self.qf,"query_goal"),self.projection(self.q,self.qf,"query_goal"))
        self.assertEqual(lookup_targets([a])[0]["terms"],["germany"])
    def test_scope_direction_and_unresolved_types(self):
        a=self.projection(self.q,self.qf,"query_goal")["occurrences"][0]
        bad=copy.deepcopy(self.bf);bad["roles"][1]["role"]="prep:from"
        b=self.projection(self.b,bad,"source_candidate")["occurrences"][0]
        self.assertNotEqual(a["signature"],b["signature"])
        bad=copy.deepcopy(self.bf);bad["roles"][1]["text"]="France"
        self.assertEqual(self.projection(self.b,bad,"source_candidate")["occurrences"],[])
        s="Jordan lives in Germany."
        f=residence(s,"lives","Jordan","Germany","source_candidate")
        r=self.projection(s,f,"source_candidate")["occurrences"][0]
        self.assertEqual(r["shape"]["slots"][1]["types"],[])
        self.assertEqual(lookup_targets([r]),[])
    def test_exact_modal_subject_and_roles_candidate_only(self):
        s="I would like to send her a gift parcel from UK to Germany."
        f=frame(s,"send","send","user_assumption",[("dative","her"),("dobj","a gift parcel"),("prep:from","UK"),("prep:to","Germany")],dep="xcomp")
        r=self.projection(s,f,"user_assumption")["occurrences"][0]
        self.assertEqual(r["shape"]["modal_operators"],["desire"])
        by_slot={x["slot"]:x for x in r["bindings"]}
        self.assertEqual(by_slot["sender"]["text"],"I")
        self.assertEqual(by_slot["recipient"]["status"],"unresolved_reference")
        self.assertEqual(by_slot["origin"]["text"],"UK")
        self.assertEqual(by_slot["destination"]["text"],"Germany")
        self.assertFalse(r["reasoning_admission"])
    def test_reference_observations_stay_candidate_only(self):
        from cpu_llm.semantic_blueprint import contract_projection
        question="Does she reside in Germany?"
        scenario="My mother lives in Germany."
        qf=residence(question,"reside","she","Germany","query_goal")
        sf=residence(scenario,"lives","My mother","Germany","user_assumption")
        with patch.dict(os.environ,{"CPU_LLM_SUN_BLUEPRINT_REFERENCES":"1"}):
            p=contract_projection(question,scenario,[qf],[sf],[],{},self.store)
            self.assertEqual(len(p["reference_observations"]),1)
            r=p["reference_observations"][0]
            self.assertEqual(question[slice(*r["span"])],"she")
            self.assertEqual(len(r["antecedent_candidates"]),1)
            self.assertFalse(r["reasoning_admission"])
            self.assertEqual(p["promotion"],"blocked")

    def test_local_type_hints_grow_from_explicit_source(self):
        from cpu_llm.semantic_query_graph import source_graph
        text="The technician is a person. The technician lives in Germany."
        offset=text.index("The technician",1)
        f=residence(text[offset:],"lives","The technician","Germany","source_candidate")
        for key in ("start","end","predicate_start","predicate_end"):f[key]+=offset
        for r in f["roles"]:
            r["start"]+=offset;r["end"]+=offset
        frames=source_graph(text)["frames"]+[f]
        a=project(text,frames,"source_candidate",self.store)["occurrences"]
        r=next(x for x in a if x["shape"]["predicate"]=="lives_in")
        by_slot={b["slot"]:b for b in r["bindings"]}
        self.assertEqual(by_slot["resident"]["types"][0]["type"],"person")
        self.assertTrue(by_slot["resident"]["type_witnesses"])
        self.assertFalse(r["reasoning_admission"])

    def test_hop_scoped_exact_hydration(self):
        from cpu_llm.semantic_hops import run_semantic_hops
        seed=row("public-p0001","Initial text.")
        hit=row("public-p0002",self.b)
        stale=row("public-p0003","Stale text.")
        secret=row("private-p0001","Secret.")
        semantic=dict(frames=[self.qf])
        c=build(self.q,"",semantic,[],[seed],scope={"public-p"})
        calls=[]
        def hydrate(ids):
            calls.append(ids);return [hit,stale,secret]
        def lookup_target(target,**kw):
            return [dict(document_id=hit["document_id"],source_sha256=text_hash(self.b)),
                    dict(document_id=stale["document_id"],source_sha256="stale"),
                    dict(document_id=secret["document_id"],source_sha256=text_hash(secret["chunk_text"]))]
        g=SimpleNamespace(blueprint_candidates=lookup_target,semantic_for_documents=lambda rows,allowed:[graph(hit["document_id"],self.b,[self.bf])])
        app=SimpleNamespace(foundation=self.store,knowledge_graph=g,
            index=SimpleNamespace(current_chunks_by_ids=hydrate,search_allowed=lambda *a,**kw:[],intent_for=lambda q:{}),
            guard=SimpleNamespace(check=lambda q:SimpleNamespace(decision="allow")))
        with patch.dict(os.environ,{"CPU_LLM_SEMANTIC_CHAIN":"0","CPU_LLM_KB_LEXICON_INDEX":"0"}):
            rows,receipt=run_semantic_hops(app,self.q,"",[seed],{}, {},allowed={"public-p"},expand=lambda app,q,rows,**kw:rows,
                verify=lambda *_:self.fail("uncompiled goal must not invoke proof"),semantic=semantic,semantic_contract=c)
        self.assertEqual([r["document_id"] for r in rows],["public-p0001","public-p0002"])
        self.assertEqual(calls,[["public-p0002","public-p0003"]])
        self.assertTrue(any(r["task"]["kind"]=="semantic_blueprint_lookup" for r in receipt["rounds"]))
        self.assertFalse(receipt["verified_candidate"])

    def test_scoped_index_lifecycle(self):
        conn=sqlite3.connect(":memory:");conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("CREATE TABLE foundation_documents(document_id TEXT PRIMARY KEY)")
        ensure(conn)
        a=self.projection(self.q,self.qf,"query_goal")["occurrences"][0]
        target=lookup_targets([a])[0]
        for doc,text in [("public-p0001",self.b),("private-p0001",self.b),("public-p0002","The applicant lives in France.")]:
            f=residence(text,"lives","The applicant",text.split()[-1][:-1],"source_candidate")
            conn.execute("INSERT INTO foundation_documents VALUES (?)",(doc,))
            p=self.projection(text,f,"source_candidate")
            insert(conn,doc,dict(source_sha256=text_hash(text),semantic_blueprint=p),self.store.release,"model")
        def find(scope,model="model"):return lookup(conn,target,allowed=scope,release=self.store.release,model=model)
        self.assertEqual([x["document_id"] for x in find({"public-p"})],["public-p0001"])
        self.assertEqual(find(set()),[])
        self.assertEqual(find({"public-p"},"wrong"),[])
        conn.execute("DELETE FROM foundation_documents WHERE document_id='public-p0001'")
        self.assertEqual(find({"public-p"}),[])
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM foundation_blueprint_occurrences").fetchone()[0],2)
        conn.close()
    def test_contract_tamper_and_scope(self):
        rows=[row("public-p0001",self.b),row("private-p0001",self.b)]
        gs=[graph(r["document_id"],self.b,[self.bf]) for r in rows]
        c=build(self.q,"",dict(frames=[self.qf]),gs,rows,scope={"public-p"})
        self.assertTrue(validate(c,self.q,"",rows,{"public-p"}))
        self.assertEqual(c["metrics"]["blueprint"]["alignments"],1)
        self.assertEqual([s["document_id"] for s in c["semantic_blueprint"]["sources"]],["public-p0001"])
        c["semantic_blueprint"]["alignments"][0]["identity_merged"]=True
        c["contract_sha256"]=_digest({k:v for k,v in c.items() if k!="contract_sha256"})
        self.assertFalse(validate(c,self.q,"",rows,{"public-p"}))
    def test_executable_residence_with_type_and_full_replay(self):
        q="Is my mother eligible?"
        a="My mother is an applicant. My mother resides in Germany."
        b="Every applicant who lives in Germany is eligible."
        def verify(s,source=b):
            rows=[row("public-p0001",source)]
            stored=[dict(document_id="public-p0001",source_sha256=text_hash(source),logical_compilation=source_compilation(source))]
            return rows,bind_compiled(rows,stored,q,s,release=self.store.release,scope={"public-p"})
        rows,r=verify(a)
        self.assertTrue(r["proof_verified"],r)
        self.assertEqual(r["decision"],"yes")
        self.assertEqual(r["proof"][0]["source"]["quote"],b)
        w=assess(dict(passages=rows),dict(status="candidate_ready",source_ids=["public-p0001"],verifier_replayed_candidate=True,trace=dict(condition_binding=r)),question=q,scenario=a,scope={"public-p"},request_id="test",release=self.store.release)
        self.assertEqual(w["status"],"verified",w)
        for invalid in (a.replace("Germany","France"),a.replace("resides","does not reside"),"My mother resides in Germany.",a.replace("My mother resides","My father resides")):
            result=verify(invalid)[1]
            self.assertFalse(result.get("decision")=="yes",result)
        self.assertIsNone(compile_atom("I live in country.",request=True))
        self.assertIsNone(compile_atom("I live in Germany or the UK.",request=True))
        with patch.dict(os.environ,{"CPU_LLM_SUN_BLUEPRINT":"0"}):
            self.assertIsNone(compile_atom("I reside in Germany.",request=True))
            self.assertFalse(verify(a)[1]["proof_verified"])
    @unittest.skipUnless(os.getenv("RESEARCH_SPACY_MODEL"),"native parser unavailable")
    def test_native_source_request_projections(self):
        import spacy
        from cpu_llm.semantic_query_graph import source_graph,prompt_graph
        nlp=spacy.load(os.environ["RESEARCH_SPACY_MODEL"])
        q=prompt_graph(self.q,"",nlp);b=source_graph(self.b,nlp)
        qa=project(self.q,q["frames"],"query_goal",self.store)
        bb=project(self.b,b["frames"],"source_candidate",self.store)
        self.assertTrue(align(qa["occurrences"],[("public-p0001",r) for r in bb["occurrences"]]),(qa,bb))
        # Actual graph transaction and correction invalidation; use the
        # already-loaded parser, not another open-predicate model load.
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from cpu_llm.knowledge_graph import KnowledgeGraph
        with TemporaryDirectory() as tmp,patch.dict(os.environ,{"CPU_LLM_SEMANTIC_QUERY_GRAPH":"1","RESEARCH_SPACY_MODEL":""}):
            g=KnowledgeGraph(Path(tmp)/"graph.db",foundation=self.store,model_version="test")
            g._semantic_nlp=nlp
            g.replace([("public-p0001",self.b)])
            stored=g.semantic_for_documents([row("public-p0001",self.b)],allowed={"public-p"})
            self.assertTrue(stored[0]["semantic_blueprint"]["occurrences"])
            target=lookup_targets(qa["occurrences"])[0]
            self.assertEqual([r["document_id"] for r in g.blueprint_candidates(target,allowed={"public-p"})],["public-p0001"])
            g.replace([("public-p0001","The applicant lives in France.")])
            self.assertEqual(g.blueprint_candidates(target,allowed={"public-p"}),[])
            g.delete_prefix("public-p")
            self.assertEqual(g.blueprint_candidates(target,allowed={"public-p"}),[])

if __name__=="__main__":unittest.main()

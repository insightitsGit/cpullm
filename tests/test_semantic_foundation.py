import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from cpu_llm.foundation_store import bundled_foundation
from cpu_llm.semantic_foundation import interpret, source_claims, relation_context
from cpu_llm.knowledge_graph import KnowledgeGraph, extract_facts
from cpu_llm.foundation_reasoning import evaluate_claim


class FoundationTest(unittest.TestCase):
    def setUp(self):
        self.store=bundled_foundation()

    def test_seed_rules_are_draft_and_ambiguous_hit_does_not_activate_physics(self):
        self.assertTrue(self.store.release.startswith("sfg-pilot-0.1:"))
        profile=interpret("Why did the box move?",self.store)
        self.assertTrue(profile["variants"])
        self.assertTrue(profile["lookups"])
        self.assertTrue(all(r["status"]=="draft_rule" for r in profile["rule_candidates"]))
        metaphor=interpret("Why was the film a hit?",self.store)
        self.assertFalse(metaphor["rule_candidates"])
        self.assertFalse(metaphor["variants"])

    def test_roles_are_directed_and_source_verified(self):
        director="Silver Harbor is a film directed by Ava Smith."
        writer="The screenplay for Silver Harbor was written by Noah Jones."
        self.assertEqual(source_claims("film",director,self.store)[0]["subject"],"Ava Smith")
        self.assertEqual(source_claims("film",writer,self.store)[0]["relation"],"authored")
        for text in ["Silver Harbor is not a film directed by Ava Smith.",
                     "Silver Harbor may be a film directed by Ava Smith.",
                     "If Silver Harbor is a film directed by Ava Smith.",
                     "Someone claimed Silver Harbor is a film directed by Ava Smith.",
                     'Silver Harbor is a film directed by Ava Smith?']:
            self.assertFalse(source_claims("film",text,self.store))
        self.assertEqual(interpret("Who wrote the screenplay for Silver Harbor?",self.store)["requested"],
                         dict(relation="authored",direction="object",entity="Silver Harbor"))
        self.assertFalse(any(f.relation=="directed" for f in extract_facts("film",director)))
        self.assertTrue(any(f.relation=="directed" for f in extract_facts("film",director,foundation=self.store)))

    def test_indexed_scope_and_deletion(self):
        with tempfile.TemporaryDirectory() as t:
            graph=KnowledgeGraph(Path(t)/"kg.db",foundation=self.store)
            graph.replace([("film-p0001","Silver Harbor is a film directed by Ava Smith."),
                           ("secret-p0001","Silver Harbor is a film directed by Other Person.")])
            request=interpret("Who directed Silver Harbor?",self.store)["requested"]
            self.assertEqual([f.subject for f in graph.foundation_neighborhood(request,allowed={"film-p"})],["Ava Smith"])
            self.assertFalse(graph.foundation_neighborhood(request,allowed=set()))
            graph.replace([("film-p0001","The film has no director stated.")],prefix="film-p")
            self.assertFalse(graph.foundation_neighborhood(request,allowed={"film-p"}))
            graph.delete_prefix("secret-p")
            self.assertFalse(graph.foundation_neighborhood(request))

    def test_impact_is_not_causation(self):
        text="A moving ball hit a stationary box, and the box began moving."
        claims=source_claims("physics",text,self.store)
        self.assertEqual([r["relation"] for r in claims],["impacts","changes_state"])
        self.assertFalse(any(r["relation"]=="causes" for r in claims))
        profile=interpret("Why did the box move?",self.store)
        packet=relation_context([dict(document_id="physics",chunk_text=text,graph_evidence=claims)],profile,{"physics"})
        self.assertEqual(len(packet["source_statements"]),2)
        self.assertFalse(relation_context([dict(document_id="physics",chunk_text=text,graph_evidence=claims)],profile,set())["source_statements"])
        self.assertFalse(relation_context([dict(document_id="physics",chunk_text="replacement",graph_evidence=claims)],profile,{"physics"})["source_statements"])
        called=[]
        def get(name):
            called.append(name)
            return SimpleNamespace(decide=lambda **kw:SimpleNamespace(value=1.0))
        result=evaluate_claim("ball","impacts","box",packet,node_get=get)
        self.assertEqual(len(result["nodes"]),18)
        self.assertEqual(called,["fuzzy"])
        self.assertEqual(result["promotion"],"blocked")
        states={n["node"]:n["status"] for n in result["nodes"]}
        self.assertEqual(states["causal"],"not_applicable")
        self.assertEqual(states["deductive"],"not_applicable")
        self.assertEqual(states["probabilistic"],"not_applicable")

    def test_source_causal_relation_can_reach_advisory_node(self):
        packet=dict(source_statements=[dict(subject="heat",predicate="causes",object="expansion",
                    quote="Heat causes expansion.",document_id="a",status="source_stated")])
        r=evaluate_claim("heat","causes","expansion",packet)
        states={n["node"]:n["status"] for n in r["nodes"]}
        self.assertEqual(states["causal"],"applied")
        self.assertEqual(states["probabilistic"],"not_applicable")
        self.assertFalse(r["index_write"])


if __name__=="__main__":
    unittest.main()

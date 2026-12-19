"""Held-out structural examples, no learned model, data or benchmark labels."""
from hashlib import sha256
from copy import deepcopy
import unittest

from cpu_llm.foundation_store import bundled_foundation
from cpu_llm.semantic_root_profile import build_root_profile, _pack


def frame(text, predicate, lemma, roles, qualifiers=(), origin="query_goal"):
    def span(surface):
        i = text.index(surface)
        return dict(text=surface, start=i, end=i+len(surface))
    return dict(text=text,start=0,end=len(text),origin=origin,
                representation="dependency_candidate",predicate=lemma,
                predicate_start=text.index(predicate),predicate_end=text.index(predicate)+len(predicate),
                roles=[dict(span(s), role=r) for r,s in roles],
                qualifiers=[dict(span(s), dependency=d) for d,s in qualifiers])


def source(text, f, doc="public-p0001"):
    return dict(document_id=doc,source_sha256=sha256(text.encode()).hexdigest(),
                frames=[dict(f,origin="source_candidate")]),dict(document_id=doc,chunk_text=text)


class RootProfileTests(unittest.TestCase):
    def setUp(self):
        self.store=bundled_foundation()
        self.question="Can my supervisor allow a transfer?"
        self.qframe=frame(self.question,"allow","allow",
                          [("nsubj","my supervisor"),("dobj","a transfer")],
                          [("aux","Can")])
        self.text="The manager permits a transfer."
        self.sframe=frame(self.text,"permits","permit",[("nsubj","The manager"),("dobj","a transfer")])
        self.graph,self.row=source(self.text,self.sframe)

    def profile(self, graphs=None, rows=None, **kw):
        return build_root_profile(dict(frames=[self.qframe]),self.question,"",
                [self.graph] if graphs is None else graphs,
                [self.row] if rows is None else rows,self.store,allowed=kw.get("allowed",{"public-p"}))

    def test_all_root_targets_exist_in_original_foundation(self):
        pack,_ = _pack()
        self.assertTrue(all(self.store.predicate(p) for values in pack["predicate_roots"].values() for p in values))

    def test_modal_reference_and_alias_alignment_are_advisory(self):
        p=self.profile()
        q=p["query_frames"][0]
        self.assertEqual(q["modal_candidates"][0]["senses"],["permission","capability","possibility"])
        self.assertEqual(q["roles"][0]["text"],"my supervisor")
        self.assertEqual(q["roles"][0]["reference_status"],"unresolved_reference_or_possessive")
        self.assertIn("permits",q["root_predicate_candidates"])
        self.assertIn("enables",q["root_predicate_candidates"])
        self.assertEqual(p["root_alignments"][0]["roots"],["permits"])
        self.assertEqual(p["root_alignments"][0]["source_sha256"],self.graph["source_sha256"])
        self.assertFalse(p["reasoning_admission"])
        self.assertFalse(p["root_alignments"][0]["reasoning_admission"])
        self.assertFalse(p["index_write"])
        self.assertEqual(p["foundation_release"],self.store.release)
        self.assertEqual(p,self.profile())

    def test_stale_hash_wrong_scope_and_conflicting_rows_refused(self):
        stale=dict(self.graph,source_sha256="bad")
        self.assertEqual(self.profile(graphs=[stale])["source_frame_count"],0)
        self.assertEqual(self.profile(allowed={"other-p"})["source_frame_count"],0)
        self.assertEqual(self.profile(allowed=set())["source_frame_count"],0)
        self.assertEqual(self.profile(rows=[self.row,dict(self.row,chunk_text="changed")])["source_frame_count"],0)
        tampered=deepcopy(self.graph)
        tampered["frames"][0]["text"]="wrong"
        self.assertEqual(self.profile(graphs=[tampered])["source_frame_count"],0)

    def test_opposite_root_not_aligned(self):
        s="The manager prohibits a transfer."
        f=frame(s,"prohibits","prohibit",[("nsubj","The manager"),("dobj","a transfer")])
        g,r=source(s,f)
        self.assertEqual(self.profile(graphs=[g],rows=[r])["root_alignments"],[])

    def test_scope_and_existing_physics_causal_edges_stay_candidates(self):
        self.question="The moving ball hits the block because of force."
        self.qframe=frame(self.question,"hits","hit",[("nsubj","The moving ball"),("dobj","the block")],
                          [("mark","because")])
        p=self.profile(graphs=[],rows=[])
        q=p["query_frames"][0]
        self.assertIn("impacts",q["root_predicate_candidates"])
        self.assertEqual(q["scope_candidates"][0]["senses"],["causal_explanation_candidate"])
        self.assertTrue(q["foundation_edge_candidates"])
        self.assertTrue(all(not e["reasoning_admission"] for e in q["foundation_edge_candidates"]))
        self.assertTrue(all(e["status"]=="foundation_hypothesis_only" for e in q["foundation_edge_candidates"]))

    def test_invalid_span_and_unparsed_roles_not_invented(self):
        self.qframe["roles"][0]["end"]+=1
        p=self.profile()
        self.assertEqual(len(p["query_frames"][0]["roles"]),1)
        self.assertEqual(p["root_alignments"],[])
        self.qframe["end"]+=1
        self.assertEqual(self.profile()["query_frames"],[])


if __name__=="__main__":
    unittest.main()

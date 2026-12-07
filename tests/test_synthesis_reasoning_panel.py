"""The advisory reasoning-node panel over Discovery Synthesis hypotheses.

The panel runs the eighteen nodes against a relation chain, marks the ones with no faithful mapping
not_applicable, stays advisory (no index write, UNVERIFIED_HYPOTHESIS), and never changes the score.
"""
from cpu_llm.compound.discovery.candidates import Candidate, Premise
from cpu_llm.compound.discovery.reasoning_panel import PANEL_SCHEMA, reasoning_panel
from cpu_llm.compound.discovery.synthesis import RelationIndex, run_synthesis
from cpu_llm.compound.schemas import EvidenceRef


def _rows(*texts):
    return [dict(document_id=f"doc{i}-p0001", chunk_text=t) for i, t in enumerate(texts, 1)]


def _candidate():
    ev = EvidenceRef.from_citation(dict(document_id="doc1-p0001", quote="A increases B.", start=0, end=10))
    prem = Premise(subject="a", predicate="increases", object="b", evidence=ev)
    return Candidate(subjects=("a",), predicate="increases", object="b", text="a may increase b.",
                     producer="cpu_synthesis", premises=(prem,))


def test_panel_runs_all_eighteen_nodes_and_is_advisory():
    cand = _candidate()
    index = RelationIndex.build(_rows("A increases B."))
    panel = reasoning_panel(cand, index)
    assert panel["schema"] == PANEL_SCHEMA
    assert panel["claim_status"] == "UNVERIFIED_HYPOTHESIS" and panel["index_write"] is False
    # every node is accounted for: applied + not_applicable + any error == 18
    assert len(panel["nodes"]) == 18
    names = {n["node"] for n in panel["nodes"]}
    assert len(names) == 18
    # temporal and spatial have no faithful mapping onto a chain
    na = {n["node"] for n in panel["nodes"] if n["status"] == "not_applicable"}
    assert {"temporal", "spatial"} <= na
    # the logic/uncertainty modes apply without an encoder
    applied = {n["node"] for n in panel["nodes"] if n["status"] == "applied"}
    assert {"fuzzy", "causal", "evidential", "deductive", "abductive", "possibilistic"} <= applied
    assert panel["consensus"] is None or 0.0 <= panel["consensus"] <= 1.0


def test_vector_nodes_need_an_encoder():
    cand = _candidate()
    index = RelationIndex.build(_rows("A increases B."))
    panel = reasoning_panel(cand, index, encode=None)
    by = {n["node"]: n for n in panel["nodes"]}
    for node in ("analogical", "case_based", "rough_set"):
        assert by[node]["status"] == "not_applicable" and "encoder" in by[node]["reason"]


def test_synthesis_attaches_panel_without_changing_scores():
    rows = _rows("Heat increases pressure.", "Pressure increases volume.", "Volume increases work.")
    base = run_synthesis("heat and work", rows, options={"reasoning_top": 0})
    withp = run_synthesis("heat and work", rows, options={"reasoning_top": 5})
    assert base["status"] == withp["status"]
    assert withp["conceptual_frontier"]["stop_reason"] == "no_encoder"
    # scores are identical with and without the advisory panel
    bs = {h["candidate_id"]: h["score"] for h in base["hypotheses"]}
    for h in withp["hypotheses"]:
        assert h["score"] == bs.get(h["candidate_id"], h["score"])
    if withp["hypotheses"]:
        assert withp["reasoned"] >= 1
        top = withp["hypotheses"][0]
        assert top["reasoning"] is not None and len(top["reasoning"]["nodes"]) == 18
        assert top["reasoning"]["index_write"] is False

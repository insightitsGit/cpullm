"""The advisory fuzzy-logic / generic-conceptual recovery pass.

It recovers graded leads from relation edges the exact Frontier scoping drops, without touching the
deterministic result, writing to the index, or promoting anything."""
import numpy as np

from cpu_llm.frontier import run_frontier
from cpu_llm.fuzzy_recovery import CLAIM_STATUS, fuzzy_conceptual_recovery, membership


def rows_of(*texts):
    return [dict(document_id=f"doc{i}-p0001", chunk_text=text) for i, text in enumerate(texts, 1)]


def fake_encoder(vectors):
    """A deterministic stand-in encoder: each listed term maps to a fixed unit vector, others are orthogonal."""
    def encode(texts):
        out = []
        for text in texts:
            key = " ".join(text.split()).casefold()
            out.append(vectors.get(key, [0.0, 0.0, 0.0, 1.0]))
        return np.asarray(out, dtype=float)
    return encode


def test_membership_is_a_monotone_ramp_above_the_floor():
    assert membership(0.4, theta=0.55) == 0.0            # below the floor: not in the neighbourhood
    assert membership(0.55, theta=0.55) == 0.0           # at the floor: zero
    assert 0.0 < membership(0.7, theta=0.55) < membership(0.9, theta=0.55) <= 1.0
    assert membership(1.0, theta=0.55) == 1.0


def test_no_encoder_is_skipped_not_an_error():
    receipt = fuzzy_conceptual_recovery("Collatz conjecture", rows_of("Periodic orbits recur."), None)
    assert receipt["status"] == "skipped" and receipt["reason"] == "no_encoder"
    assert receipt["leads"] == [] and receipt["index_write"] is False


def test_conceptual_neighbour_recovers_an_edge_the_exact_pass_drops():
    # "no nontrivial cycle" shares no word with "periodic orbit", so exact Frontier scopes it out.
    rows = rows_of("Periodic orbits cause bounded trajectories.")
    base = run_frontier("no nontrivial cycle", rows)
    assert base["status"] == "insufficient_evidence" and not base["hypotheses"]
    # The encoder places the topic near "periodic orbit" but not near "bounded trajectory".
    encode = fake_encoder({
        "nontrivial cycle": [1.0, 0.0, 0.0, 0.0],
        "periodic orbits": [0.96, 0.28, 0.0, 0.0],
        "bounded trajectories": [0.0, 1.0, 0.0, 0.0],
    })
    receipt = fuzzy_conceptual_recovery("no nontrivial cycle", rows, encode, theta=0.5)
    assert receipt["status"] == "advisory_leads"
    lead = receipt["leads"][0]
    assert lead["claim_status"] == CLAIM_STATUS and lead["promotion"] == "blocked"
    assert lead["anchor"].casefold() == "periodic orbits" and "cause" in lead["relation"]
    assert lead["evidence"] and lead["evidence"][0]["document_id"] == "doc1-p0001"
    assert 0.0 < lead["membership"] <= 1.0 and 0.0 < lead["confidence"] <= 1.0


def test_hedged_edge_scores_below_an_equivalent_plain_edge():
    terms = {"cycle": [1.0, 0, 0, 0], "ring": [0.95, 0.31, 0, 0], "closure": [0, 1.0, 0, 0]}
    plain = fuzzy_conceptual_recovery("cycle", rows_of("A ring causes closure."),
                                      fake_encoder(terms), theta=0.5)
    hedged = fuzzy_conceptual_recovery("cycle", rows_of("A ring may cause closure."),
                                       fake_encoder(terms), theta=0.5)
    assert plain["leads"] and hedged["leads"]
    assert hedged["leads"][0]["confidence"] < plain["leads"][0]["confidence"]


def test_recovery_never_writes_or_promotes():
    rows = rows_of("Periodic orbits cause bounded trajectories.")
    encode = fake_encoder({"nontrivial cycle": [1.0, 0, 0, 0], "periodic orbits": [0.96, 0.28, 0, 0],
                           "bounded trajectories": [0, 1.0, 0, 0]})
    receipt = fuzzy_conceptual_recovery("no nontrivial cycle", rows, encode, theta=0.5)
    assert receipt["index_write"] is False and receipt["promotion"] == "blocked"
    assert all(lead["claim_status"] == CLAIM_STATUS for lead in receipt["leads"])

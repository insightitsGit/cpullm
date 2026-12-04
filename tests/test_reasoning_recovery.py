"""The multi-node reasoning recovery used for invention and when Frontier finds nothing on the topic.

It generalises the fuzzy pass: the fuzzy conceptual reach is scored by an ensemble (fuzzy membership,
inductive source support, Dempster-Shafer belief, abductive convergence), stays advisory (no index
writes, UNVERIFIED_HYPOTHESIS), and skips cleanly with no encoder.
"""
import numpy as np

from cpu_llm.reasoning_recovery import DEFAULT_NODES, reasoning_recovery


def rows_of(*texts):
    return [dict(document_id=f"doc{i}-p0001", chunk_text=text) for i, text in enumerate(texts, 1)]


def fake_encoder(vectors):
    def encode(texts):
        out = [vectors.get(" ".join(t.split()).casefold(), [0.0, 0.0, 0.0, 1.0]) for t in texts]
        return np.asarray(out, dtype=float)
    return encode


NEAR = {"nontrivial cycle": [1.0, 0.0, 0.0, 0.0], "periodic orbits": [0.96, 0.28, 0.0, 0.0],
        "bounded trajectories": [0.0, 1.0, 0.0, 0.0]}


def test_no_encoder_is_skipped_not_an_error():
    receipt = reasoning_recovery("Collatz conjecture", rows_of("Periodic orbits recur."), None)
    assert receipt["status"] == "skipped" and receipt["reason"] == "no_encoder"
    assert receipt["leads"] == [] and receipt["index_write"] is False


def test_recovers_and_scores_a_lead_with_the_node_ensemble():
    rows = rows_of("Periodic orbits cause bounded trajectories.")
    receipt = reasoning_recovery("no nontrivial cycle", rows, fake_encoder(NEAR), theta=0.5)
    assert receipt["status"] == "advisory_leads"
    assert receipt["nodes_used"] == list(DEFAULT_NODES)
    lead = receipt["leads"][0]
    assert lead["claim_status"] == "UNVERIFIED_HYPOTHESIS" and lead["promotion"] == "blocked"
    # the ensemble annotates each lead with every node's reading
    ens = lead["ensemble"]
    assert 0.0 < ens["fuzzy_membership"] <= 1.0
    assert ens["sources"] == 1 and 0.0 < ens["inductive_support"] <= 1.0
    assert 0.0 <= ens["evidential_belief"] <= 1.0


def test_belief_rises_with_more_independent_sources():
    one = reasoning_recovery("no nontrivial cycle",
                             rows_of("Periodic orbits cause bounded trajectories."),
                             fake_encoder(NEAR), theta=0.5)["leads"][0]
    many = reasoning_recovery("no nontrivial cycle",
                              rows_of("Periodic orbits cause bounded trajectories.",
                                      "Periodic orbits cause bounded trajectories.",
                                      "Periodic orbits cause bounded trajectories."),
                              fake_encoder(NEAR), theta=0.5)["leads"][0]
    # same fuzzy membership, but more distinct documents -> higher inductive support -> higher belief
    assert many["ensemble"]["sources"] > one["ensemble"]["sources"]
    assert many["ensemble"]["evidential_belief"] > one["ensemble"]["evidential_belief"]


def test_recovery_never_writes_or_promotes():
    receipt = reasoning_recovery("no nontrivial cycle",
                                 rows_of("Periodic orbits cause bounded trajectories."),
                                 fake_encoder(NEAR), theta=0.5)
    assert receipt["index_write"] is False and receipt["promotion"] == "blocked"
    assert all(lead["claim_status"] == "UNVERIFIED_HYPOTHESIS" for lead in receipt["leads"])


def test_appliance_reasoning_recovery_skips_without_an_encoder():
    from cpu_llm.pipeline import Appliance
    app = object.__new__(Appliance)
    app.tenant_id = "test"
    receipt = app.reasoning_recovery("any topic", rows=rows_of("Periodic orbits recur."))
    assert receipt["status"] == "skipped" and receipt["index_write"] is False

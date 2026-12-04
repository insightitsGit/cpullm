"""The conceptual-reasoning node package: the registry, the two-way contract, and each node's maths.

Every node is advisory (no index writes, UNVERIFIED_HYPOTHESIS) and exposes the modes it lists in ``supports``.
"""
import numpy as np
import pytest

from cpu_llm.reasoning import CLAIM_STATUS, available, describe, get
from cpu_llm.reasoning.base import ReasoningResult

EXPECTED = {"fuzzy", "probabilistic", "analogical", "causal", "counterfactual", "compositional", "deductive",
            "inductive", "abductive", "rough_set", "evidential", "case_based", "argumentation", "modal",
            "temporal", "spatial", "nonmonotonic", "possibilistic"}


def v(*xs):
    return np.array(xs, dtype=float)


def test_eighteen_nodes_all_registered_and_ready():
    assert set(available()) == EXPECTED and len(available()) == 18
    assert all(row["status"] == "ready" for row in describe())


def test_every_decide_result_is_advisory():
    results = [
        get("fuzzy").decide(degrees=[0.8, 0.6]),
        get("probabilistic").decide(prior=0.5, likelihood_if_true=0.9, likelihood_if_false=0.2),
        get("analogical").decide(a=v(1, 0), b=v(1, 1), c=v(0, 0), d=v(0, 1)),
        get("causal").decide(edges=[("x", "y", 0.8)], cause="x", effect="y"),
        get("counterfactual").decide(structural={"y": [("x", 2.0)]}, exogenous={"x": 1.0, "y": 0.0},
                                     intervention={"x": 3.0}, outcome="y"),
        get("compositional").decide(parts=[0.9, 0.8]),
        get("deductive").decide(facts=["a"], rules=[(["a"], "b")], goal="b"),
        get("inductive").decide(supporting=8, total=10),
        get("abductive").decide(hypotheses=[{"name": "H", "prior": 0.5, "coverage": 0.9}]),
        get("rough_set").decide(granules=[[1, 2], [3, 4]], target={1, 2, 3}),
        get("evidential").decide(masses=[{("a",): 0.6, ("a", "b"): 0.4}], query=["a"]),
        get("case_based").decide(query=v(1, 0), cases=[(v(1, 0.1), "x")], k=1),
        get("argumentation").decide(arguments=["a", "b"], attacks=[("a", "b")]),
        get("modal").decide(worlds_truth={"w1": True, "w2": False}),
        get("temporal").decide(interval_a=(0, 2), interval_b=(3, 5)),
        get("spatial").decide(region_a={1, 2}, region_b={1, 2, 3}),
        get("nonmonotonic").decide(prerequisite="bird", conclusion="flies", facts=["bird"]),
        get("possibilistic").decide(distribution={"a": 1.0, "b": 0.3}, event=["a"]),
    ]
    assert len(results) == 18
    for r in results:
        assert isinstance(r, ReasoningResult)
        assert r.index_write is False and r.promotion == "blocked" and r.claim_status == CLAIM_STATUS
        assert 0.0 <= r.value <= 1.0
        assert r.public()["schema"].startswith("reasoning.")


def test_unknown_node_names_the_known_ones():
    with pytest.raises(KeyError, match="unknown reasoning node"):
        get("telepathic")


# --- maths spot-checks, one per node where the number is exact ---

def test_fuzzy_and_or():
    assert get("fuzzy").decide(degrees=[0.5, 0.4], tnorm="product").value == pytest.approx(0.2)
    assert get("fuzzy").decide(degrees=[0.5, 0.4], connective="or", tnorm="product").value == pytest.approx(0.7)


def test_bayes_posterior():
    r = get("probabilistic").decide(prior=0.5, likelihood_if_true=0.9, likelihood_if_false=0.1)
    assert r.value == pytest.approx(0.9)


def test_causal_path_is_product_of_weights():
    r = get("causal").decide(edges=[("x", "m", 0.9), ("m", "y", 0.8), ("x", "y", 0.0)], cause="x", effect="y")
    assert r.value == pytest.approx(0.72)


def test_counterfactual_twin_network_change():
    # y = 2x; x goes 1 -> 3, so y goes 2 -> 6; normalised change (6-2)/(2+6) = 0.5.
    r = get("counterfactual").decide(structural={"y": [("x", 2.0)]}, exogenous={"x": 1.0, "y": 0.0},
                                     intervention={"x": 3.0}, outcome="y")
    assert r.value == pytest.approx(0.5) and r.detail["counterfactual"] == pytest.approx(6.0)


def test_deductive_chains_modus_ponens():
    r = get("deductive").decide(facts=["a"], rules=[(["a"], "b"), (["b"], "c")], goal="c")
    assert r.value == 1.0 and [s["conclusion"] for s in r.detail["proof"]] == ["b", "c"]
    assert get("deductive").decide(facts=["a"], rules=[(["b"], "c")], goal="c").value == 0.0


def test_inductive_laplace():
    assert get("inductive").decide(supporting=8, total=10).value == pytest.approx(9 / 12)


def test_rough_set_accuracy():
    r = get("rough_set").decide(granules=[[1, 2], [3, 4]], target={1, 2, 3})
    assert r.value == pytest.approx(0.5)  # lower {1,2}=2 over upper {1,2,3,4}=4


def test_evidential_combination_is_conflict_normalised():
    r = get("evidential").decide(masses=[{("a",): 0.6, ("a", "b"): 0.4}, {("a",): 0.7, ("a", "b"): 0.3}],
                                 query=["a"])
    assert 0.0 <= r.value <= 1.0 and r.detail["plausibility"] >= r.value


def test_argumentation_grounded_extension():
    r = get("argumentation").decide(arguments=["a", "b", "c"], attacks=[("a", "b"), ("b", "c")], query="c")
    # a unattacked -> in; b attacked by a -> out; c attacked only by out b -> in.
    assert r.detail["query_accepted"] is True and set(r.detail["accepted"]) == {"a", "c"}


def test_temporal_allen_and_ltl():
    assert get("temporal").decide(interval_a=(0, 2), interval_b=(2, 4)).label == "allen:meets"
    assert get("temporal").decide(trace=[False, False, True], operator="eventually").detail["holds"] is True
    assert get("temporal").decide(trace=[True, False], operator="always").detail["holds"] is False


def test_spatial_rcc8():
    assert get("spatial").decide(region_a={1, 2}, region_b={3, 4}).label == "rcc8:DC"
    assert get("spatial").decide(region_a={1, 2}, region_b={1, 2}).label == "rcc8:EQ"
    assert get("spatial").decide(region_a={1, 2}, region_b={1, 2, 3}).label == "rcc8:PP"


def test_nonmonotonic_retracts_on_defeater():
    held = get("nonmonotonic").decide(prerequisite="bird", conclusion="flies", facts=["bird"])
    defeated = get("nonmonotonic").decide(prerequisite="bird", conclusion="flies",
                                          facts=["bird", "penguin"], defeaters=["penguin"])
    assert held.value == 1.0 and defeated.value == 0.0


def test_possibilistic_necessity_is_one_minus_possibility_of_complement():
    r = get("possibilistic").decide(distribution={"a": 1.0, "b": 0.3}, event=["a"])
    assert r.value == pytest.approx(0.7) and r.detail["possibility"] == pytest.approx(1.0)


# --- embed-first mode spot-checks ---

def test_appliance_can_call_any_node_both_ways():
    from cpu_llm.pipeline import Appliance
    app = object.__new__(Appliance)
    app.tenant_id = "test"
    assert len(app.reasoning_nodes()) == 18
    decided = app.reason("probabilistic", prior=0.5, likelihood_if_true=0.9, likelihood_if_false=0.1)
    assert decided["value"] == pytest.approx(0.9) and decided["index_write"] is False
    embedded = app.reason("fuzzy", mode="embed", signals=[0.75, 0.45], theta=0.5)
    assert embedded["representation"] == [0.5, 0.0] and embedded["claim_status"] == CLAIM_STATUS
    with pytest.raises(ValueError):
        app.reason("fuzzy", mode="sideways", degrees=[0.5])


def test_embed_modes_produce_representations():
    assert get("fuzzy").embed(signals=[0.75, 0.45], theta=0.5) == [0.5, 0.0]
    probs = get("probabilistic").embed(scores=[2.0, 0.0, 0.0])
    assert probs[0] > probs[1] and abs(sum(probs) - 1.0) < 1e-9
    completion = get("analogical").embed(a=v(1, 0), b=v(1, 1), c=v(0, 0))
    assert np.allclose(completion, v(0, 1))
    granules = get("rough_set").embed(items=[v(1, 0), v(1, 0.01), v(0, 1)], threshold=0.9)
    assert [0, 1] in granules and [2] in granules
    nearest = get("case_based").embed(query=v(1, 0), cases=[(v(1, 0.1), "x"), (v(0, 1), "y")], k=1)
    assert nearest[0][0] == 0
    centroid = get("inductive").embed(instances=[v(0, 0), v(2, 2)])["prototype"]
    assert np.allclose(centroid, v(1, 1))

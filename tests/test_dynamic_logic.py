"""Unit tests for the gated dynamic-logic combiner in core (cpu_llm.reasoning.dynamic) and the opt-in
reason_about(combine="dynamic") surface. No Postgres/encoder needed."""
from cpu_llm.reasoning.dynamic import combine_dynamic, readings_to_values


def _nodes(**over):
    base = dict(deductive=1.0, evidential=1.0, abductive=1.0, argumentation=1.0, nonmonotonic=1.0,
                causal=0.9, compositional=0.9, inductive=0.9, fuzzy=0.9, probabilistic=0.9, modal=0.4)
    base.update(over)
    return base


def test_supported():
    out = combine_dynamic(_nodes(), chain_present=True)
    assert out["verdict"] == "supported" and out["conflict"] is False


def test_against_on_veto():
    out = combine_dynamic(_nodes(argumentation=0.0), chain_present=True)
    assert out["verdict"] == "against" and out["conflict"] is False


def test_against_without_chain():
    assert combine_dynamic(_nodes(), chain_present=False)["verdict"] == "against"


def test_contested():
    out = combine_dynamic(_nodes(), chain_present=True, contested=True)
    assert out["verdict"] == "contested"


def test_never_conflicts_even_with_wide_spread():
    assert combine_dynamic(_nodes(fuzzy=0.98, causal=0.02), chain_present=True)["conflict"] is False


def test_readings_to_values_filters_non_applied():
    nodes = [dict(node="deductive", status="applied", value=0.8),
             dict(node="causal", status="not_applicable", value=None),
             dict(node="fuzzy", status="error", value=None)]
    assert readings_to_values(nodes) == {"deductive": 0.8}

"""Capability proposals remain non-authorizing and respect semantic scope."""
from cpu_llm.semantic_request_compiler import compile_semantic_request
from cpu_llm.semantic_capability_mapping import map_semantic_request


def test_explain_frontier_maps_to_brief_not_frontier():
    request = compile_semantic_request("Explain how Frontier works.")
    mapped = map_semantic_request(request)
    assert [p["capability"] for p in mapped["proposals"]] == ["brief"]
    assert all(p["execution_authorized"] is False for p in mapped["proposals"])


def test_negated_capability_has_no_eligible_proposal():
    request = compile_semantic_request("Do not run Frontier.")
    # The explicit run operation is preserved, but negation blocks consideration.
    mapped = map_semantic_request(request)
    assert mapped["proposals"][0]["eligible_for_consideration"] is False
    assert mapped["proposals"][0]["reason"] == "negated_request"


def test_direct_frontier_request_is_only_a_candidate():
    request = compile_semantic_request("Frontier: AI bottlenecks.")
    mapped = map_semantic_request(request)
    assert mapped["proposals"][0]["capability"] == "frontier"
    assert mapped["proposals"][0]["eligible_for_consideration"] is True
    assert mapped["proposals"][0]["execution_authorized"] is False


def test_conditional_candidate_is_not_eligible_for_consideration():
    request = compile_semantic_request("If the source is current, research PostgreSQL.")
    mapped = map_semantic_request(request)
    assert mapped["proposals"][0]["eligible_for_consideration"] is False
    assert mapped["proposals"][0]["reason"] == "conditional_request"


def test_operation_to_capability_mapping_is_versioned():
    mapped = map_semantic_request(compile_semantic_request("Calculate 2 plus 2."))
    assert mapped["mapping_version"] == "sun-capability-map-v1"
    assert mapped["proposals"][0]["capability"] == "math"

def test_explicit_run_command_maps_named_capability():
    mapped = map_semantic_request(compile_semantic_request("Run Frontier."))
    assert [p["capability"] for p in mapped["proposals"]] == ["frontier"]
    assert mapped["proposals"][0]["execution_authorized"] is False

def test_permission_language_does_not_create_an_eligible_proposal():
    mapped = map_semantic_request(compile_semantic_request("You may research PostgreSQL."))
    assert mapped["proposals"][0]["eligible_for_consideration"] is False
    assert mapped["proposals"][0]["reason"] == "non_directive_modality"

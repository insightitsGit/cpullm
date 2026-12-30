"""Capability proposals remain non-authorizing and use registered flag paths."""
from cpu_llm.flag_contract import mapping_records
from cpu_llm.semantic_request_compiler import compile_semantic_request
from cpu_llm.semantic_capability_mapping import map_semantic_request


def test_explain_frontier_maps_to_explain_flag_not_frontier():
    mapped = map_semantic_request(compile_semantic_request("Explain how Frontier works."))
    assert [p["flag_path"] for p in mapped["proposals"]] == ["state.explain"]
    assert all(p["execution_authorized"] is False for p in mapped["proposals"])


def test_negated_capability_is_retained_but_not_eligible():
    mapped = map_semantic_request(compile_semantic_request("Do not run Frontier."))
    assert mapped["proposals"][0]["flag_path"] == "request.frontier"
    assert mapped["proposals"][0]["eligible_for_consideration"] is False
    assert mapped["proposals"][0]["reason"] == "negated_request"


def test_direct_frontier_request_is_only_a_candidate():
    mapped = map_semantic_request(compile_semantic_request("Frontier: AI bottlenecks."))
    assert mapped["proposals"][0]["flag_path"] == "request.frontier"
    assert mapped["proposals"][0]["eligible_for_consideration"] is True
    assert mapped["proposals"][0]["execution_authorized"] is False


def test_conditional_candidate_is_not_eligible_for_consideration():
    prompt = "If the source is current, Research PostgreSQL using KBs: docs, code."
    mapped = map_semantic_request(compile_semantic_request(prompt))
    assert mapped["proposals"][0]["flag_path"] == "request.cross_domain"
    assert mapped["proposals"][0]["eligible_for_consideration"] is False
    assert mapped["proposals"][0]["reason"] == "conditional_request"


def test_operation_to_flag_mapping_is_versioned():
    mapped = map_semantic_request(compile_semantic_request("Calculate 2 plus 2."))
    assert mapped["mapping_version"] == "sun-capability-map-v1"
    assert mapped["proposals"][0]["flag_path"] == "state.math"


def test_explicit_run_command_maps_named_capability():
    mapped = map_semantic_request(compile_semantic_request("Run Frontier."))
    assert [p["flag_path"] for p in mapped["proposals"]] == ["request.frontier"]
    assert mapped["proposals"][0]["execution_authorized"] is False


def test_permission_language_does_not_create_an_eligible_proposal():
    mapped = map_semantic_request(compile_semantic_request("You may calculate 2 plus 2."))
    assert mapped["proposals"][0]["eligible_for_consideration"] is False
    assert mapped["proposals"][0]["reason"] == "non_directive_modality"


def test_every_proposed_path_exists_in_authoritative_flag_contract():
    registered = {row["path"] for row in mapping_records()}
    mapped = map_semantic_request(compile_semantic_request(
        "Compare PostgreSQL and SQLite. Calculate 2 plus 2. Frontier: AI bottlenecks."
    ))
    assert {p["flag_path"] for p in mapped["proposals"]} <= registered

def test_deep_search_maps_to_registered_deep_flag():
    mapped = map_semantic_request(compile_semantic_request(
        "Search all available chunks for retention policy."
    ))
    assert mapped["proposals"][0]["flag_path"] == "state.deep"
    assert mapped["proposals"][0]["eligible_for_consideration"] is True

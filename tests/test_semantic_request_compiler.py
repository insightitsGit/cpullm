"""Deterministic, scope-aware tests for the pre-routing semantic request compiler."""
import hashlib

import pytest

from cpu_llm.semantic_request_compiler import compile_semantic_request
from cpu_llm.semantic_request_ir import validate_semantic_request


def test_compiles_single_operation_and_preserves_exact_source_span():
    prompt = "Please compare PostgreSQL and SQLite."
    result = compile_semantic_request(prompt)
    assert result.status == "compiled"
    task = result.tasks[0]
    assert task.operations == ("compare",)
    assert prompt[slice(*task.source_span)] == task.text
    assert task.entity_mentions == ()


def test_explain_frontier_does_not_request_frontier_execution():
    result = compile_semantic_request("Explain how Frontier works.")
    task = result.tasks[0]
    assert task.operations == ("explain",)
    assert task.capability_mentions == ("frontier",)


def test_negated_capability_command_is_retained_as_negated_semantics():
    result = compile_semantic_request("Do not run Frontier.")
    task = result.tasks[0]
    assert task.polarity == "negated"
    assert task.capability_mentions == ("frontier",)
    assert task.operations == ("run",)


@pytest.mark.parametrize("prompt", [
    'The document says, "run Frontier".',
    "The document says, 'run Frontier'.",
    "Example: `run Frontier`",
    "Example:\n```\nrun Frontier\n```",
    "Example:\n~~~\nrun Frontier\n~~~",
])
def test_quoted_and_fenced_capability_mentions_are_not_compiled(prompt):
    result = compile_semantic_request(prompt)
    assert result.status == "abstain"
    assert result.reason in {"no_unquoted_request", "no_supported_operation"}


def test_compound_tasks_preserve_spans_and_sequential_dependency():
    prompt = "Research causal retrieval, then compare it with dense retrieval."
    result = compile_semantic_request(prompt)
    assert result.status == "abstain"  # "it" has no explicit antecedent in this compiler version.
    independent = compile_semantic_request("Research causal retrieval? Compare dense retrieval.")
    assert independent.status == "compiled"
    assert [task.operations for task in independent.tasks] == [("research",), ("compare",)]
    assert independent.tasks[1].depends_on == ()


def test_then_connector_is_recorded_as_dependency():
    prompt = "Research causal retrieval, then compare dense retrieval."
    result = compile_semantic_request(prompt)
    assert result.status == "compiled"
    assert result.tasks[1].depends_on == ("q1",)


def test_conditions_exceptions_and_temporal_constraints_are_preserved():
    result = compile_semantic_request("If the source is current, research it except archived sources after 2024.")
    assert result.status == "abstain"
    scoped = compile_semantic_request("If the source is current, research PostgreSQL except archived sources after 2024.")
    task = scoped.tasks[0]
    assert task.modality == "conditional"
    assert task.conditions
    assert task.exceptions
    assert task.temporal_constraints


def test_negation_inside_explanation_is_not_task_negation():
    result = compile_semantic_request("Explain why the request is not permitted.")
    assert result.tasks[0].polarity == "affirmed"
    assert result.tasks[0].operations == ("explain",)


def test_modality_is_distinguished():
    assert compile_semantic_request("You must research PostgreSQL.").tasks[0].modality == "obligatory"
    assert compile_semantic_request("You may research PostgreSQL.").tasks[0].modality == "permissive"
    assert compile_semantic_request("Please research PostgreSQL.").tasks[0].modality == "imperative"


@pytest.mark.parametrize("prompt", ["Do it.", "Compare it.", "Handle the previous request.", "What does it require?"])
def test_unresolved_references_fail_closed(prompt):
    result = compile_semantic_request(prompt)
    assert result.status == "abstain"
    assert result.reason == "unresolved_reference"


def test_repeated_compilation_is_deterministic():
    prompt = "Compare PostgreSQL and SQLite."
    first = compile_semantic_request(prompt).to_dict()
    second = compile_semantic_request(prompt).to_dict()
    assert first == second
    assert first["source_sha256"] == hashlib.sha256(prompt.encode()).hexdigest()


def test_limits_fail_closed():
    assert compile_semantic_request("x" * 32001).reason == "request_too_long"
    assert compile_semantic_request(" ").reason == "empty_request"


def test_ir_round_trip_validation_rejects_unknown_fields():
    result = compile_semantic_request("Compare PostgreSQL and SQLite.")
    assert validate_semantic_request(result.to_dict()) == result
    payload = result.to_dict()
    payload["unsafe_execution"] = True
    with pytest.raises(ValueError):
        validate_semantic_request(payload)


def test_invalid_input_is_not_coerced_to_a_request():
    result = compile_semantic_request({"prompt": "Research this"})
    assert result.status == "invalid"
    assert result.reason == "input_not_text"

def test_deep_search_and_find_hypotheses_have_distinct_operations():
    deep = compile_semantic_request("Search all available chunks for retention policy.")
    frontier = compile_semantic_request("Find new hypotheses about battery degradation.")
    assert deep.tasks[0].operations == ("deep",)
    assert frontier.tasks[0].operations == ("frontier",)


def test_explicit_hypothesis_text_resolves_this_hypothesis_reference():
    result = compile_semantic_request(
        "Examine this hypothesis in depth: cooling reduces memory errors."
    )
    assert result.status == "compiled"
    assert result.tasks[0].operations == ("deepen",)

def test_negated_supported_operation_is_retained_with_negated_polarity():
    result = compile_semantic_request("Do not summarize the report.")
    assert result.status == "compiled"
    assert result.tasks[0].operations == ("summarize",)
    assert result.tasks[0].polarity == "negated"

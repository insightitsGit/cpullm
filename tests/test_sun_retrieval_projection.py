"""Unit tests for the conservative SUN retrieval projection."""
import hashlib
import pytest
from cpu_llm.prompt_intent import route_prompt
from cpu_llm.semantic_request_compiler import compile_semantic_request
from cpu_llm.sun_retrieval_projection import SUN_RETRIEVAL_PROJECTION_SCHEMA, project_semantic_request

def _project(prompt, intent=None):
    compiled = compile_semantic_request(prompt)
    if intent is None:
        intent = route_prompt(prompt)
    return project_semantic_request(compiled, prompt, intent)

def test_complete_existing_relation_request_projects_deterministically():
    prompt = "Does Ada have a passport?"
    first, second = _project(prompt), _project(prompt)
    assert first.status == "ready"
    assert first.targets[0].to_dict() == {
        "kind": "relation", "subject": "ada", "predicate": "has", "object": "passport",
        "direction": "subject", "task_id": "q1", "provenance": "prompt_intent.requested",
    }
    assert first.query_variants[0].text == "ada has passport"
    assert first.to_dict() == second.to_dict()
    assert first.request_sha256 == hashlib.sha256(prompt.encode()).hexdigest()

@pytest.mark.parametrize("prompt", [
    "What causes corrosion?", "How long does a tortoise live?",
    "Compare PostgreSQL and SQLite.",
])
def test_underspecified_or_non_relation_requests_abstain(prompt):
    result = _project(prompt)
    assert result.status == "abstain"
    assert not result.targets and not result.query_variants

def test_relation_cues_alone_never_create_a_target():
    result = _project("Research whether corrosion causes failure.")
    assert result.status == "abstain"
    assert result.abstention_reasons == ("no_explicit_prompt_intent_relation",)

def test_negated_and_conditional_requests_abstain():
    negated = _project("Do not compare Ada and Grace.")
    conditional = _project("If the source is current, research PostgreSQL.")
    assert negated.status == "abstain"
    assert "negated_request_not_projected" in negated.abstention_reasons
    assert conditional.status == "abstain"
    assert "scoped_request_not_projected" in conditional.abstention_reasons

def test_quoted_and_fenced_relation_text_is_not_projected():
    fenced = "Example:\n" + chr(96) * 3 + "\nDoes Ada have a passport?\n" + chr(96) * 3
    for prompt in ('The document says, "Does Ada have a passport?".', fenced):
        result = _project(prompt)
        assert result.status == "abstain"
        assert not result.targets

def test_hash_mismatch_abstains_and_binds_to_resolved_request():
    prompt = "Does Ada have a passport?"
    compiled = compile_semantic_request(prompt)
    result = project_semantic_request(compiled, "Does Ada have an ID?", route_prompt(prompt))
    assert result.status == "abstain"
    assert result.abstention_reasons == ("semantic_request_hash_mismatch",)
    assert result.request_sha256 == hashlib.sha256(b"Does Ada have an ID?").hexdigest()

def test_prompt_intent_disagreement_and_invalid_shape_abstain():
    prompt = "Does Ada have a passport?"
    compiled = compile_semantic_request(prompt)
    mismatch = {"schema": "prompt-intent-v1", "requested": {
        "relation": "has", "direction": "subject", "entity": "Ada",
    }}
    result = project_semantic_request(compiled, prompt, mismatch)
    assert result.status == "abstain"
    assert result.abstention_reasons == ("relation_subject_or_object_underspecified",)
    assert project_semantic_request(compiled, prompt, {"schema": "wrong"}).status == "abstain"

def test_conflicting_prompt_intent_relation_abstains():
    prompt = "Does Ada have a passport?"
    compiled = compile_semantic_request(prompt)
    conflicting = {"schema": "prompt-intent-v1", "requested": {
        "relation": "causes", "direction": "subject", "entity": "Ada", "object": "passport",
    }}
    result = project_semantic_request(compiled, prompt, conflicting)
    assert result.status == "abstain"
    assert result.abstention_reasons == ("prompt_intent_semantic_disagreement",)


def test_prompt_intent_arguments_must_appear_in_compiled_task():
    prompt = "Does Ada have a passport?"
    compiled = compile_semantic_request(prompt)
    unrelated = {"schema": "prompt-intent-v1", "requested": {
        "relation": "has", "direction": "subject", "entity": "Grace", "object": "passport",
    }}
    result = project_semantic_request(compiled, prompt, unrelated)
    assert result.status == "abstain"
    assert result.abstention_reasons == ("prompt_intent_arguments_not_grounded_in_task_text",)


def test_projection_has_no_authority_bearing_fields():
    payload = _project("Does Ada have a passport?").to_dict()
    assert payload["schema"] == SUN_RETRIEVAL_PROJECTION_SCHEMA
    assert not ({"allowed_sources", "tenant", "as_of", "permissions", "guard_override",
                 "execution_authorized", "index_write", "database_predicate"} & set(payload))
    assert set(payload) == {"schema", "request_sha256", "status", "deterministic", "targets",
                            "query_variants", "evidence_intents", "constraints", "abstention_reasons"}

def test_compound_request_abstains_instead_of_flattening_tasks():
    prompt = "Research PostgreSQL. Compare SQLite and MySQL."
    result = _project(prompt)
    assert result.status == "abstain"
    assert result.abstention_reasons == ("compound_request_requires_task_level_projection",)

"""PostgreSQL-backed retrieval acceptance after the math corpus has been ingested."""
import os

import pytest

from cpu_llm.pipeline import Appliance


@pytest.fixture
def math_appliance():
    dsn = os.environ.get("VECTORPRISM_PG_DSN")
    if not dsn:
        pytest.skip("VECTORPRISM_PG_DSN is not configured")
    with Appliance(
        namespace="mathematical-knowledge",
        dsn=dsn,
        small_talk=False,
    ) as app:
        yield app


def test_pgvector_retrieves_math_source_chunks_with_provenance(math_appliance):
    hits = math_appliance.index.search(
        "secp256k1 Weierstrass elliptic curve",
        top_k=20,
    )
    matching = [
        hit for hit in hits
        if "secp256k1" in str(hit.get("chunk_text", "")).casefold()
        and "weierstrass curve" in str(hit.get("chunk_text", "")).casefold()
    ]
    assert matching, "pgvector did not retrieve the source chunk defining secp256k1"
    assert any(
        str(hit.get("document_id", "")).startswith("mathkb-facts-math-ref-math-field-01")
        for hit in matching
    ), "retrieved math chunk lost its stable source identifier"


def test_persisted_graph_retrieves_connected_curve_facts(math_appliance):
    facts = math_appliance.knowledge_graph.neighborhood("secp256k1", hops=3)
    triples = {(fact.subject, fact.relation, fact.object) for fact in facts}

    assert ("secp256k1", "is_a", "Weierstrass curve") in triples
    assert ("A Weierstrass curve", "is_a", "elliptic curve") in triples
    assert any(
        fact.document_id.startswith("mathkb-facts-math-ref-math-field-")
        and fact.sentence == "secp256k1 is a Weierstrass curve."
        for fact in facts
    )


def test_reingestion_keeps_one_current_graph_fact(math_appliance):
    facts = math_appliance.knowledge_graph.neighborhood("secp256k1", hops=1)
    matches = [
        fact for fact in facts
        if fact.subject == "secp256k1"
        and fact.relation == "is_a"
        and fact.object == "Weierstrass curve"
    ]
    assert len(matches) == 1

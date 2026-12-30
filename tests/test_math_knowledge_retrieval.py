"""End-to-end source-backed graph retrieval checks for the math/ECDSA corpus.

These tests exercise the deterministic graph sidecar independently of pgvector:
the graph must return only extracted source facts and retain their source IDs.
"""
from cpu_llm.knowledge_graph import KnowledgeGraph, extract_facts
from cpu_llm.math_ingest import build_documents


def _corpus_chunks():
    documents, _ = build_documents()
    return [
        (f"{document.name}-p{index:04d}", paragraph)
        for document in documents
        for index, paragraph in enumerate(document.paragraphs, start=1)
    ]


def test_math_ecdsa_graph_retrieves_curve_definition_with_provenance(tmp_path):
    chunks = _corpus_chunks()
    graph = KnowledgeGraph(tmp_path / "math-ecdsa-graph.sqlite")
    graph.replace(chunks)

    facts = graph.neighborhood("secp256k1", hops=3)
    triples = {(fact.subject, fact.relation, fact.object) for fact in facts}

    assert ("secp256k1", "is_a", "Weierstrass curve") in triples
    assert ("A Weierstrass curve", "is_a", "elliptic curve") in triples
    curve_fact = next(
        fact for fact in facts
        if fact.subject == "secp256k1"
        and fact.relation == "is_a"
        and fact.object == "Weierstrass curve"
    )
    assert curve_fact.document_id == "mathkb-facts_math-ref-math-field-01-p0001"
    assert curve_fact.sentence == "secp256k1 is a Weierstrass curve."


def test_math_ecdsa_graph_retrieves_key_definition_and_source_id(tmp_path):
    graph = KnowledgeGraph(tmp_path / "math-ecdsa-graph.sqlite")
    graph.replace(_corpus_chunks())

    facts = graph.neighborhood("private key", hops=1)
    match = next(
        fact for fact in facts
        if fact.subject == "The private key"
        and fact.relation == "is_a"
        and fact.object == "secret scalar"
    )
    assert match.document_id == "mathkb-facts_math-ref-math-key-01-p0001"
    assert match.sentence == "The private key is a secret scalar."


def test_math_ecdsa_graph_replacement_is_idempotent(tmp_path):
    chunks = _corpus_chunks()
    graph = KnowledgeGraph(tmp_path / "math-ecdsa-graph.sqlite")

    graph.replace(chunks)
    first = graph.neighborhood("secp256k1", hops=3)
    graph.replace(chunks)
    second = graph.neighborhood("secp256k1", hops=3)

    signature = lambda rows: [
        (f.subject, f.relation, f.object, f.document_id, f.sentence)
        for f in rows
    ]
    assert signature(second) == signature(first)


def test_graph_does_not_promote_unsupported_ecdsa_claims_to_facts():
    # "Produces" is not in the deliberately bounded affirmative extraction grammar.
    # This is a guardrail, not a claim that the relation is unimportant.
    assert extract_facts(
        "nonce-reuse",
        "Nonce reuse produces an identical signature component r.",
    ) == []

"""The hypothesize composition: merge Frontier + conceptual_frontier, evaluate with the panel, rank.

Pure-logic test with a fake appliance mirroring the real route shapes -- no database or encoder. It checks the
claims merge across generators, the advisory envelope holds, and grounded / cross-corroborated / testable claims
outrank bare ones.
"""
import cpu_llm.hypothesize as H
from cpu_llm.hypothesize import _key, _merge, _premises, hypothesize_one


def _cite(doc, quote):
    return {"document_id": doc, "quote": quote, "start": 0, "end": len(quote)}


class FakeApp:
    namespace = "test"

    def conceptual_frontier(self, topic):
        return {"status": "completed", "stop_reason": "rotation_complete", "target_concept": topic,
                "candidates": [
                    {"subject": "nonce leakage", "relation": "causes", "object": "the hidden number problem",
                     "status": "candidate", "evidence": [_cite("d1-p0001", "Nonce leakage causes the hidden number problem.")]},
                    {"subject": "the hidden number problem", "relation": "increases", "object": "nonce leakage",
                     "status": "disputed", "counterevidence": [{"document_id": "d9-p0001"}],
                     "evidence": [_cite("d2-p0001", "Side-channel attacks enable nonce leakage.")]},
                ]}

    def ask(self, message, **kw):
        return {"frontier": {"status": "hypotheses", "hypotheses": [
            # same claim as the first conceptual one -> should merge and gain a second route
            {"anchors": ["nonce leakage", "the hidden number problem"], "relation": "causes",
             "text": "nonce leakage drives the hidden number problem",
             "citations": [_cite("d1-p0001", "Nonce leakage causes the hidden number problem.")],
             "falsification_test": {"design": "inject biased nonces; attempt HNP recovery"},
             "check": {"lead_status": "testable"}, "scores": {"novelty": 0.6}},
            # a frontier-only ungrounded claim
            {"anchors": ["weak rng", "nonce reuse"], "relation": "increases",
             "text": "weak rng increases nonce reuse", "citations": [], "check": {"lead_status": "coverage_gap"}},
        ]}}

    def reason_about(self, subject, relation, obj, *, premises=()):
        # higher reading when premises back the claim
        n = len(premises or [])
        return {"schema": "synthesis-reasoning-panel-v1", "claim_status": "UNVERIFIED_HYPOTHESIS",
                "promotion": "blocked", "index_write": False, "coverage": 1.0 if n else 0.0,
                "consensus": 0.8 if n else 0.2, "conflict": True, "applied": 14,
                "by_family": {"logic": {"mean": 0.9 if n else 0.3, "n": 5}},
                "support": {"high": ["deductive"] if n else [], "low": ["counterfactual"]}}


def test_premises_normalises_citations_and_evidence():
    p = _premises("a", "causes", "b", [{"document_id": "x-p1", "quote": "A causes B.", "start": 0, "end": 10},
                                       {"no": "doc"}, "junk"])
    assert len(p) == 1 and p[0]["document_id"] == "x-p1" and p[0]["subject"] == "a" and p[0]["object"] == "b"


def test_merge_unions_routes_for_identical_claims():
    a = [{"subject": "x", "relation": "causes", "object": "y", "route": "conceptual_frontier", "premises": []}]
    b = [{"subject": "X", "relation": "causes", "object": "Y ", "route": "frontier",
          "premises": [_cite("d-p1", "x causes y")]}]
    merged = _merge(a, b)
    assert len(merged) == 1
    assert merged[0]["routes"] == ["conceptual_frontier", "frontier"]
    assert len(merged[0]["premises"]) == 1  # richer premises kept


def test_hypothesize_is_advisory_and_ranks_grounded_corroborated_first(monkeypatch):
    monkeypatch.setattr(H, "_math_check", lambda app, text: {"status": "not_applicable"})
    receipt = hypothesize_one(FakeApp(), "the hidden number problem")
    assert receipt["claim_status"] == "UNVERIFIED_HYPOTHESIS"
    assert receipt["promotion"] == "blocked" and receipt["index_write"] is False
    claims = receipt["claims"]
    assert claims, "expected at least one claim"
    top = claims[0]
    # the claim found by BOTH generators, grounded, with a ready test, ranks first
    assert _key(top["subject"], top["relation"], top["object"]) == _key("nonce leakage", "causes",
                                                                        "the hidden number problem")
    assert set(top["routes"]) == {"conceptual_frontier", "frontier"}
    assert top["lead_status"] == "testable" and top["premises"]
    # the ungrounded frontier-only claim must rank below a grounded one
    scores = [c["score"] for c in claims]
    assert scores == sorted(scores, reverse=True)
    ungrounded = next(c for c in claims if c["object"].casefold() == "nonce reuse")
    assert ungrounded["score"] < top["score"]


def test_disputed_claim_is_penalised(monkeypatch):
    monkeypatch.setattr(H, "_math_check", lambda app, text: {"status": "not_applicable"})
    receipt = hypothesize_one(FakeApp(), "the hidden number problem")
    disputed = next((c for c in receipt["claims"] if c.get("counterevidence")), None)
    assert disputed is not None and disputed["evaluation"]["conflict"] is True

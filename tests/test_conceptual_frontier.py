from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np

from cpu_llm.access import CallerContext
from cpu_llm.conceptual_frontier import conceptual_target, run_pilot
from cpu_llm.frontier import FrontierLimits
from cpu_llm.pipeline import Appliance


def test_question_is_compiled_to_a_target_concept_or_skipped():
    assert conceptual_target("Do I qualify for redundancy pay?") == "redundancy pay"
    assert conceptual_target("What happened?") is None


def test_rotation_preserves_exact_premises_and_never_promotes():
    rows = [
        {"document_id": "one-p0001", "chunk_text": "Heating causes expansion."},
        {"document_id": "two-p0001", "chunk_text": "Cooling causes contraction."},
    ]
    vectors = {"heating": [1, 0], "expansion": [2, 0], "cooling": [0, 1],
               "contraction": [1, 1], "compression": [1, 1]}
    limits = FrontierLimits(max_results=4, min_results=1, max_candidates=20)
    encode = lambda texts: np.array([vectors[text.casefold()] for text in texts])
    result = run_pilot("compression", rows, encode, limits=limits)
    assert result["status"] == "completed"
    assert result == run_pilot("compression", rows, encode, limits=limits)
    assert result["promotion"] == "blocked" and not result["index_write"]
    candidate = next(row for row in result["candidates"] if row["object"].casefold() == "expansion")
    assert candidate["claim_status"] == "UNVERIFIED_HYPOTHESIS"
    assert {proof["document_id"] for proof in candidate["evidence"]} == {"one-p0001", "two-p0001"}
    assert result["rotations"][candidate["rotation"]]["rotation"] == ["analogical", "abductive", "argumentation"]


def test_conceptual_frontier_strict_mode_stops_before_retrieval():
    app = SimpleNamespace(guard=SimpleNamespace(check=lambda _: SimpleNamespace(decision="allow")))
    result = Appliance.conceptual_frontier(app, "heat", strict_evidence=True)
    assert result["status"] == "policy_blocked"
    assert result["stop_reason"] == "strict_evidence"


def test_appliance_filters_hits_to_caller_scope_before_reasoning(monkeypatch):
    index = Mock()
    index.search_allowed.return_value = [
        {"document_id": "allowed-p0001", "chunk_text": "Allowed."},
        {"document_id": "other-p0001", "chunk_text": "Outside scope."},
    ]
    context = CallerContext.make("tenant", "reviewer", {"allowed-p"})
    app = SimpleNamespace(tenant_id="tenant", index=index,
                          guard=SimpleNamespace(check=lambda _: SimpleNamespace(decision="allow")))
    pilot = Mock(return_value={"status": "completed"})
    monkeypatch.setattr("cpu_llm.conceptual_frontier.run_pilot", pilot)
    result = Appliance.conceptual_frontier(app, "heating", caller=context, as_of=17)
    assert result["retrieved_chunk_ids"] == ["allowed-p0001"]
    assert pilot.call_args.args[1] == [index.search_allowed.return_value[0]]
    assert index.search_allowed.call_args.kwargs["as_of"] == 17

"""Native specialist adapter status preservation tests."""
from types import SimpleNamespace

from cpu_llm.math_meta_adapters import derive_handler, guarded_specialist_handler, math_handler


def _app():
    return SimpleNamespace(
        tenant_id="tenant",
        guard=SimpleNamespace(check=lambda _: SimpleNamespace(decision="allow")),
    )


def test_math_adapter_preserves_exact_and_approximate_statuses(monkeypatch):
    from cpu_llm import math_node

    monkeypatch.setattr(math_node, "execute_math", lambda *a, **k: {
        "answer_status": "computed", "answer": "42",
        "math": {"verification": {"passed": True, "strength": "exact"}},
    })
    exact = math_handler(_app(), "Math: 6*7", "6*7")({})
    assert exact["status"] == "contributed"
    assert exact["native_status"] == "computed"
    assert exact["verification_strength"] == "exact"

    monkeypatch.setattr(math_node, "execute_math", lambda *a, **k: {
        "answer_status": "computed_approximate", "answer": "3.14",
    })
    approximate = math_handler(_app(), "Math: pi", "pi")({})
    assert approximate["status"] == "contributed"
    assert approximate["native_status"] == "computed_approximate"
    assert approximate["verification_strength"] == "approximate"


def test_math_unsupported_is_not_applicable_not_a_success(monkeypatch):
    from cpu_llm import math_node
    monkeypatch.setattr(math_node, "execute_math", lambda *a, **k: {
        "answer_status": "unsupported", "answer": None,
    })
    result = math_handler(_app(), "Math: prove X", "prove X")({})
    assert result["status"] == "not_applicable"
    assert result["native_status"] == "unsupported"


def test_derive_refutation_is_preserved_as_a_useful_contribution(monkeypatch):
    from cpu_llm import derive_node
    monkeypatch.setattr(derive_node, "execute_derive", lambda *a, **k: {
        "answer_status": "contradicted", "answer": None,
        "derive": {"status": "refuted", "counterexample": {"at": "x=0"}},
    })
    result = derive_handler(_app(), "Show x=1", "Show x=1")({})
    assert result["status"] == "contributed"
    assert result["native_status"] == "contradicted"
    assert result["contribution_kind"] == "refutation"
    assert result["result"]["derive"]["counterexample"]["at"] == "x=0"


def test_derive_incomplete_is_not_promoted(monkeypatch):
    from cpu_llm import derive_node
    monkeypatch.setattr(derive_node, "execute_derive", lambda *a, **k: {
        "answer_status": "partial", "derive": {"status": "incomplete"},
    })
    result = derive_handler(_app(), "Show A=B", "Show A=B")({})
    assert result["status"] == "failed"
    assert result["native_status"] == "partial"
    assert result["verification_strength"] == "none"


def test_guarded_specialist_adapter_keeps_not_applicable_distinct():
    adapter = guarded_specialist_handler(
        "sun", lambda ctx: {"status": "unsupported_request", "proof_verified": False},
        accepted_native_statuses={"candidate_ready"},
        not_applicable_statuses={"unsupported_request", "disabled"},
    )
    result = adapter({})
    assert result["status"] == "not_applicable"
    assert result["native_status"] == "unsupported_request"

"""Tests for the mathematical meta-node orchestration core."""
from cpu_llm import math_meta_node as meta


def _common():
    return {
        "decompose": lambda ctx: {"status": "contributed", "subproblems": ["p1"]},
        "conceptual": lambda ctx: {"status": "contributed", "interpretation": "checked"},
        "sun": lambda ctx: {"status": "contributed", "logic": "consistent"},
        "operational": lambda ctx: {"status": "contributed", "calculation": "candidate"},
    }


def test_random_order_is_reproducible_and_recorded():
    handlers = _common()
    handlers["frontier"] = lambda ctx: {"status": "contributed", "hypothesis": "unverified"}
    handlers["llm"] = lambda ctx: {"status": "contributed", "proposal": "advisory"}
    kwargs = dict(
        handlers=handlers,
        kb_validate=lambda ctx: {"status": "ready", "sources": ["math-kb:1"]},
        verify=lambda ctx: {"passed": True, "strength": "exact", "result": "42"},
        seed=17,
    )
    first = meta.solve("Compute the answer", **kwargs)
    second = meta.solve("Compute the answer", **kwargs)
    assert first["scenario_order"] == second["scenario_order"]
    assert first["seed"] == 17
    assert first["status"] == "verified_exact"
    assert first["accepted_scenario"] == first["scenario_attempts"][-1]["scenario"]


def test_failed_scenario_rotates_to_another_path():
    scenarios = {"alpha_first": ("alpha",), "beta_fallback": ("beta",)}
    seed = next(n for n in range(100) if meta._order_scenarios(scenarios, n)[1][0] == "alpha_first")
    handlers = {
        "decompose": lambda ctx: {"status": "contributed", "subproblems": ["p1"]},
        "alpha": lambda ctx: {"status": "failed", "reason": "no useful derivation"},
        "beta": lambda ctx: {"status": "contributed", "candidate": "x=2"},
    }
    result = meta.solve(
        "Solve x", handlers=handlers,
        kb_validate=lambda ctx: {"status": "ready"},
        verify=lambda ctx: {"passed": True, "strength": "exact", "result": "x=2"},
        seed=seed, scenarios=scenarios,
    )
    assert result["scenario_order"] == ["alpha_first", "beta_fallback"]
    assert [a["status"] for a in result["scenario_attempts"]] == ["unresolved", "verified"]
    assert result["accepted_scenario"] == "beta_fallback"
    assert result["result"] == "x=2"


def test_kb_validation_expands_and_rechecks_with_a_bound():
    calls = {"validate": 0, "expand": 0}

    def validate(ctx):
        calls["validate"] += 1
        return {"status": "missing"} if calls["validate"] == 1 else {"status": "ready"}

    def expand(ctx):
        calls["expand"] += 1
        return {"status": "contributed", "added_candidates": 2}

    result = meta.solve(
        "Use a definition", handlers=_common(), kb_validate=validate,
        kb_expand=expand,
        verify=lambda ctx: {"passed": True, "strength": "source_backed", "result": "supported"},
        seed=3, max_kb_rounds=2,
        scenarios={"conceptual": ("conceptual", "sun", "operational")},
    )
    assert result["status"] == "verified_source_backed"
    assert calls == {"validate": 2, "expand": 1}
    assert len(result["kb_rounds"]) == 2


def test_unverified_candidate_cannot_be_published():
    result = meta.solve(
        "Find a relation", handlers=_common(),
        kb_validate=lambda ctx: {"status": "ready"},
        verify=lambda ctx: {"passed": False, "strength": "unverified", "reason": "hypothesis only"},
        seed=2,
        scenarios={"conceptual": ("conceptual", "sun", "operational")},
    )
    assert result["status"] == "unresolved"
    assert result["accepted_scenario"] is None
    assert "result" not in result


def test_incomplete_kb_stops_before_solver_scenarios():
    called = {"specialist": False}
    handlers = _common()
    handlers["conceptual"] = lambda ctx: called.update(specialist=True) or {"status": "contributed"}
    result = meta.solve(
        "Question", handlers=handlers,
        kb_validate=lambda ctx: {"status": "missing"},
        kb_expand=lambda ctx: {"status": "failed"},
        verify=lambda ctx: {"passed": True, "strength": "exact"},
        max_kb_rounds=2,
    )
    assert result["status"] == "kb_incomplete"
    assert called["specialist"] is False


def test_unwired_scenarios_are_reported_not_silently_skipped():
    result = meta.solve(
        "Question",
        handlers={
            "decompose": lambda ctx: {"status": "contributed"},
            "conceptual": lambda ctx: {"status": "contributed"},
        },
        kb_validate=lambda ctx: {"status": "ready"},
        verify=lambda ctx: {"passed": True, "strength": "exact"},
    )
    assert result["status"] == "unresolved"
    assert result["scenario_order"] == []
    assert "conceptual_first" in result["unavailable_scenarios"]

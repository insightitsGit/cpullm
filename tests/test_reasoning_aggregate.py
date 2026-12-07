"""The shared node-aggregation core and the unified reason_about router.

aggregate() groups per-node readings by reasoning family, flags disagreement between modes, and carries no
verdict of truth. reason_about() is the one-call entry: the caller names a claim, the router selects the
faithful nodes, runs them, and returns that grouped, conflict-aware summary -- advisory, nothing promoted.
"""
from cpu_llm.compound.discovery.reasoning_panel import reason_about
from cpu_llm.reasoning.aggregate import FAMILIES, aggregate, family_of


def test_every_node_belongs_to_exactly_one_family():
    seen = [n for nodes in FAMILIES.values() for n in nodes]
    assert len(seen) == 18 and len(set(seen)) == 18
    assert family_of("fuzzy") == "uncertainty" and family_of("deductive") == "logic"


def test_aggregate_groups_and_averages_applied_readings():
    nodes = [
        dict(node="fuzzy", status="applied", value=0.8),
        dict(node="evidential", status="applied", value=0.6),
        dict(node="deductive", status="applied", value=1.0),
        dict(node="temporal", status="not_applicable", value=None),
    ]
    summary = aggregate(nodes)
    assert summary["applied"] == 3
    assert summary["by_family"]["uncertainty"]["n"] == 2
    assert summary["by_family"]["logic"]["n"] == 1
    assert 0.0 <= summary["consensus"] <= 1.0
    assert summary["conflict"] is False


def test_aggregate_flags_conflict_when_modes_disagree_strongly():
    nodes = [
        dict(node="deductive", status="applied", value=0.95),
        dict(node="abductive", status="applied", value=0.05),
    ]
    summary = aggregate(nodes)
    assert summary["conflict"] is True
    assert "deductive" in summary["support"]["high"] and "abductive" in summary["support"]["low"]
    assert "disagree" in summary["rationale"]


def test_aggregate_handles_no_applied_readings():
    nodes = [dict(node="temporal", status="not_applicable", value=None)]
    summary = aggregate(nodes)
    assert summary["applied"] == 0 and summary["consensus"] is None
    assert "No reasoning mode" in summary["rationale"]


def test_reason_about_runs_all_eighteen_and_stays_advisory():
    panel = reason_about(
        "elliptic curve discrete log", "is reduced by", "Shor's algorithm",
        premises=[dict(document_id="doc1-p0001", quote="Shor's algorithm reduces the ECDLP.",
                       subject="elliptic curve discrete log", relation="is reduced by",
                       object="Shor's algorithm", start=0, end=30)],
    )
    assert panel["claim_status"] == "UNVERIFIED_HYPOTHESIS"
    assert panel["promotion"] == "blocked" and panel["index_write"] is False
    assert len(panel["nodes"]) == 18
    # the shared aggregate fields are present
    assert "by_family" in panel and "rationale" in panel and "conflict" in panel
    assert panel["consensus"] is None or 0.0 <= panel["consensus"] <= 1.0


def test_reason_about_needs_no_rows_or_encoder():
    panel = reason_about("a", "increases", "b")
    # with no premises the chain is unsupported, but the panel still runs every node honestly
    assert len(panel["nodes"]) == 18
    na = {n["node"] for n in panel["nodes"] if n["status"] == "not_applicable"}
    assert {"temporal", "spatial"} <= na

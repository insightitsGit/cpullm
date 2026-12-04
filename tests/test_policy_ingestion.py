import copy
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from cpu_llm.access import CallerContext, SourceForbidden
from cpu_llm.pipeline import Appliance
from cpu_llm.policy_ingestion import llm_policy_extractor
from cpu_llm.policy_node import PolicyFormatError
from cpu_llm.source_ids import id_in_prefix


GENERAL = "Unused purchases can be returned."
EXCEPTION = "Final-sale items cannot be returned, even when unused."


def fixture(tmp_path):
    app = object.__new__(Appliance)
    app.tenant_id = "test-policy"
    app.state_dir = tmp_path
    app.guard = SimpleNamespace(check=lambda _: SimpleNamespace(decision="allow"))
    chunks = {"store-p0001": GENERAL, "store-p0002": EXCEPTION}

    def read(prefixes, **_):
        return ([{"document_id": key, "chunk_text": text} for key, text in chunks.items()
                 if any(id_in_prefix(key, prefix) for prefix in prefixes)], 123)

    app.index = SimpleNamespace(strict_source_rows=read)
    app.catalog_chunks = Mock(side_effect=lambda rows: chunks.update(rows))
    return app, chunks


def rule(key, outcome, fact, chunk, quote, overrides=None):
    return {"id": key, "outcome": outcome, "overrides": overrides,
            "conditions": [[{"fact": fact, "value": True}]],
            "evidence": [{"document_id": chunk, "quote": quote}]}


def extractor():
    return llm_policy_extractor(lambda prompt: {"rules": [
        rule("standard", "allow", "unused", "store-p0001", GENERAL),
        rule("final", "deny", "final sale", "store-p0002", EXCEPTION, "standard"),
    ]})


def draft(app, **kwargs):
    return app.draft_policy("store", "returns", extractor(), effective_from="2026-07-01", **kwargs)


def query(day="2026-07-03", scenario="unused\nfinal sale"):
    return f"Approved policy: returns\nSource: store\nEffective on: {day}\nScenario:\n{scenario}"


def test_draft_has_no_runtime_authority_and_publish_indexes_each_rule(tmp_path):
    app, _ = fixture(tmp_path)
    reviewed = draft(app)
    assert reviewed["rules"][0]["evidence"][0]["start"] == 0
    app.catalog_chunks.assert_not_called()
    assert app.ask(query())["answer_status"] == "insufficient_evidence"
    publication = app.publish_policy(reviewed, approval_sha256=reviewed["approval_sha256"])
    assert len(publication["rule_chunk_ids"]) == 2
    result = app.ask(query())
    assert result["policy"]["decision"] == "deny"
    assert result["policy"]["branches"][0]["governing_rules"] == ["final"]
    assert {proof["document_id"] for proof in result["answer_evidence"]} == {"store-p0001", "store-p0002"}
    assert app.ask(query(scenario="unused"))["policy"]["decisive_unknowns"] == ["final sale"]
    assert app.ask(query(scenario="unused\nnot final sale"))["policy"]["decision"] == "allow"


def test_requires_exact_approval_and_fresh_source(tmp_path):
    app, chunks = fixture(tmp_path)
    reviewed = draft(app)
    altered = copy.deepcopy(reviewed)
    altered["rules"][0]["outcome"] = "deny"
    with pytest.raises(PolicyFormatError, match="digest"):
        app.publish_policy(altered, approval_sha256=reviewed["approval_sha256"])
    chunks["store-p0001"] += " Updated."
    with pytest.raises(PolicyFormatError, match="changed"):
        app.publish_policy(reviewed, approval_sha256=reviewed["approval_sha256"])
    app.catalog_chunks.assert_not_called()


def test_effective_dates_overlap_and_publication_retry(tmp_path):
    app, _ = fixture(tmp_path)
    first = draft(app, effective_until="2026-08-01")
    approval = first["approval_sha256"]
    assert app.publish_policy(first, approval_sha256=approval) == app.publish_policy(first, approval_sha256=approval)
    overlap = app.draft_policy("store", "returns", extractor(), effective_from="2026-07-15")
    with pytest.raises(PolicyFormatError, match="overlaps"):
        app.publish_policy(overlap, approval_sha256=overlap["approval_sha256"])
    assert app.ask(query("2026-08-01"))["answer_status"] == "insufficient_evidence"
    second = app.draft_policy("store", "returns", extractor(), effective_from="2026-08-01")
    app.publish_policy(second, approval_sha256=second["approval_sha256"])
    assert app.ask(query("2026-08-01"))["policy"]["publication"]["approval_sha256"] == second["approval_sha256"]


def test_readers_can_decide_but_cannot_extract_or_publish(tmp_path):
    app, _ = fixture(tmp_path)
    reader = CallerContext.make(app.tenant_id, "reader", {"store-p"})
    callback = Mock()
    with pytest.raises(SourceForbidden):
        app.draft_policy("store", "returns", callback, effective_from="2026-07-01", caller=reader)
    callback.assert_not_called()
    admin = CallerContext.make(app.tenant_id, "admin", {"store-p"}, role="admin")
    reviewed = draft(app, caller=admin)
    with pytest.raises(SourceForbidden):
        app.publish_policy(reviewed, approval_sha256=reviewed["approval_sha256"], caller=reader)
    app.publish_policy(reviewed, approval_sha256=reviewed["approval_sha256"], caller=admin)
    assert app.ask(query(), caller=reader)["policy"]["decision"] == "deny"
    partial = CallerContext.make(app.tenant_id, "reader", {"store-p0001"})
    assert app.ask(query(), caller=partial)["answer_status"] == "insufficient_evidence"


def test_source_changes_and_projection_tampering_stop_runtime(tmp_path):
    app, chunks = fixture(tmp_path)
    reviewed = draft(app)
    published = app.publish_policy(reviewed, approval_sha256=reviewed["approval_sha256"])
    key = published["rule_chunk_ids"][0]
    saved = chunks[key]
    chunks[key] = "Rule standard: Deny always."
    assert "projection" in app.ask(query())["reply"]["text"]
    chunks[key] = saved
    chunks["store-p0002"] += " Updated."
    assert "snapshot" in app.ask(query())["reply"]["text"]


def test_extractor_quote_must_be_unique_and_verbatim(tmp_path):
    app, chunks = fixture(tmp_path)
    chunks["store-p0001"] = f"{GENERAL} {GENERAL}"
    bad = llm_policy_extractor(lambda _: {"rules": [rule("standard", "allow", "unused", "store-p0001", GENERAL)]})
    with pytest.raises(PolicyFormatError, match="exactly once"):
        app.draft_policy("store", "returns", bad, effective_from="2026-07-01")
    app.catalog_chunks.assert_not_called()


def test_explicit_supersession_preserves_history_and_rolls_back_failed_projection(tmp_path):
    app, _ = fixture(tmp_path)
    first = draft(app)
    prior = first["approval_sha256"]
    app.publish_policy(first, approval_sha256=prior)
    second = app.draft_policy("store", "returns", extractor(), effective_from="2026-08-01")
    current = second["approval_sha256"]
    write = app.catalog_chunks.side_effect
    app.catalog_chunks.side_effect = RuntimeError("index unavailable")
    with pytest.raises(RuntimeError, match="index unavailable"):
        app.publish_policy(second, approval_sha256=current, supersedes=prior)
    assert app.ask(query("2026-08-01"))["policy"]["publication"]["approval_sha256"] == prior
    app.catalog_chunks.side_effect = write
    app.publish_policy(second, approval_sha256=current, supersedes=prior)
    assert app.ask(query("2026-07-31"))["policy"]["publication"]["effective_until"] == "2026-08-01"
    publication = app.ask(query("2026-08-01"))["policy"]["publication"]
    assert publication["approval_sha256"] == current and publication["supersedes"] == prior

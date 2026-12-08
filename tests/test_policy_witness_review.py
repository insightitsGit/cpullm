from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from cpu_llm.policy_ingestion import check_policy_draft, draft_policy, publish_policy
from cpu_llm.policy_node import PolicyFormatError


def test_witnesses_detect_an_unconditional_extraction_and_gate_indexing(tmp_path):
    text = "An unused item may be returned. A used item must not be returned."
    rows = [{"document_id": "store-p0001", "chunk_text": text}]
    app = SimpleNamespace(
        tenant_id="policy-test", state_dir=tmp_path,
        index=SimpleNamespace(strict_source_rows=lambda *args, **kwargs: (rows, 123)),
        catalog_chunks=Mock(),
    )
    first, second = text.split(". ", 1)
    first += "."

    def rule(rule_id, outcome, condition, start, quote):
        return {"id": rule_id, "outcome": outcome, "overrides": None,
                "conditions": condition, "evidence": [{"document_id": "store-p0001",
                    "start": start, "end": start + len(quote), "quote": quote}]}

    rejected = draft_policy(app, "store", "returns",
                            lambda _: [rule("allow", "allow", [[]], 0, first)],
                            effective_from="2026-07-01")
    witnesses = [{"scenario": "unused = true", "expected": "allow"},
                 {"scenario": "unused = false", "expected": "deny"},
                 {"scenario": "", "expected": "clarify"}]
    report = check_policy_draft(app, rejected, witnesses)
    assert not report["passed"]
    assert [row["actual"] for row in report["witnesses"]] == ["invalid", "invalid", "allow"]
    with pytest.raises(PolicyFormatError, match="fails at least one"):
        publish_policy(app, rejected, approval_sha256=rejected["approval_sha256"], witnesses=witnesses)
    app.catalog_chunks.assert_not_called()
    fixed = draft_policy(app, "store", "returns", lambda _: [
        rule("allow", "allow", [[{"fact": "unused", "value": True}]], 0, first),
        rule("deny", "deny", [[{"fact": "unused", "value": False}]], len(first) + 1, second),
    ], effective_from="2026-07-01")
    approved = publish_policy(app, fixed, approval_sha256=fixed["approval_sha256"], witnesses=witnesses)
    assert approved["witness_review"]["passed"]
    app.catalog_chunks.assert_called_once()

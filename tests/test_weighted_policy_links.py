from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from cpu_llm.policy_ingestion import draft_policy, publish_policy, retrieve_policy_rules
from cpu_llm.policy_links import expand_links
from cpu_llm.policy_node import PolicyFormatError, execute_policy
from cpu_llm.source_ids import id_in_prefix


def test_weighted_traversal_is_bounded_and_scoped():
    links = [
        {"from": "base", "to": "low", "relation": "references", "retrieval_weight": 0.4},
        {"from": "base", "to": "high", "relation": "requires", "retrieval_weight": 0.8},
        {"from": "high", "to": "base", "relation": "references", "retrieval_weight": 1},
        {"from": "base", "to": "foreign", "relation": "requires", "retrieval_weight": 1},
    ]
    result = expand_links(["base"], links, allowed={"base", "low", "high"}, budget=2)
    assert result["ids"] == ["base", "high"]
    assert result["expansions"][0]["path_weight"] == 0.8
    assert expand_links(["base"], links, allowed={"base", "low", "high"}, budget=3)["ids"] == [
        "base", "high", "low"
    ]


def test_published_weighted_links_do_not_change_overrides(tmp_path):
    text = "Returns are allowed. Final sale overrides the return rule. Keep the receipt."
    chunks = {"store-p0001": text}

    def read(prefixes, **_):
        return ([dict(document_id=key, chunk_text=value) for key, value in chunks.items()
                 if any(id_in_prefix(key, prefix) for prefix in prefixes)], 123)

    app = SimpleNamespace(
        tenant_id="weighted-policy", state_dir=tmp_path,
        index=SimpleNamespace(strict_source_rows=read, search_allowed=Mock()),
        guard=SimpleNamespace(check=lambda _: SimpleNamespace(decision="allow")),
        catalog_chunks=lambda items: chunks.update(items),
    )

    def cite(quote):
        start = text.index(quote)
        return dict(document_id="store-p0001", start=start, end=start + len(quote), quote=quote)

    base, exception, receipt = (cite(quote) for quote in (
        "Returns are allowed.", "Final sale overrides the return rule.", "Keep the receipt."
    ))
    rules = [
        dict(id="base", outcome="allow", overrides=None, conditions=[[]], evidence=[base]),
        dict(id="exception", outcome="deny", overrides="base",
             conditions=[[dict(fact="final sale", value=True)]], evidence=[exception]),
        dict(id="receipt", outcome="allow", overrides=None,
             conditions=[[dict(fact="use receipt route", value=True)]], evidence=[receipt]),
    ]
    links = [
        {"from": "exception", "to": "base", "relation": "overrides",
         "retrieval_weight": 0.1, "evidence": exception},
        {"from": "base", "to": "receipt", "relation": "references",
         "retrieval_weight": 0.9, "evidence": receipt},
    ]
    with pytest.raises(PolicyFormatError, match="does not match"):
        draft_policy(app, "store", "returns", lambda _: rules, effective_from="2026-07-01",
                     links=[{**links[0], "evidence": {**exception, "quote": "fabricated"}}])
    draft = draft_policy(app, "store", "returns", lambda _: rules, effective_from="2026-07-01", links=links)
    published = publish_policy(app, draft, approval_sha256=draft["approval_sha256"])
    app.index.search_allowed.return_value = [{"document_id": published["rule_chunk_ids"][0]}]
    result = retrieve_policy_rules(app, "store", "returns", "2026-07-15", "return an item", top_k=1, budget=2)
    assert result["ids"] == ["base", "receipt"]
    result = retrieve_policy_rules(app, "store", "returns", "2026-07-15", "return an item", top_k=1, budget=3)
    assert result["ids"] == ["base", "receipt", "exception"]
    answer = execute_policy(app, "Approved policy: returns\nSource: store\nEffective on: 2026-07-15\n"
                                 "Scenario:\nfinal sale = true\nuse receipt route = false")
    assert answer["policy"]["decision"] == "deny"
    assert answer["policy"]["branches"][0]["governing_rules"] == ["exception"]

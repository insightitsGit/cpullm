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


def test_optional_policy_assistant_suggests_checks_without_deciding(tmp_path):
    app, _ = fixture(tmp_path)
    reviewed = draft(app)
    app.publish_policy(reviewed, approval_sha256=reviewed["approval_sha256"])
    request = query(scenario="unused")
    baseline = app.ask(request)
    app.policy_assistant = Mock(return_value='{"rule_ids":["final"],"fact_requests":["final sale"]}')
    result = app.ask(request)
    assert result["policy"].pop("assistance") == {
        "status": "unverified_suggestion", "rule_ids": ["final"], "fact_requests": ["final sale"],
    }
    assert result == baseline
    app.policy_assistant.assert_called_once()
    assert EXCEPTION in app.policy_assistant.call_args.args[1]
    app.ask(query())
    app.policy_assistant.assert_called_once()

    for raw in (
        '{"rule_ids":["unknown"],"fact_requests":[]}',
        '{"rule_ids":["standard"],"fact_requests":["unused"]}',
        '{"rule_ids":["standard"],"fact_requests":[],"decision":"allow"}',
    ):
        app.policy_assistant.return_value = raw
        assert app.ask(request) == baseline
    app.policy_assistant.side_effect = TimeoutError
    assert app.ask(request) == baseline


def test_reviewed_claims_return_verified_partial_with_grounding(tmp_path):
    app, chunks = fixture(tmp_path)
    quote = ("You do not have to order and pay for the product yourself - "
             "a friend, local council, charity or housing association can do it for you.")
    chunks["vat-p0001"] = quote
    reviewed = app.draft_policy(
        "vat", "paying for a qualifying aid",
        llm_policy_extractor(lambda _: {"rules": [
            rule("someone-else-can-pay", "allow", "qualifying aid", "vat-p0001", quote),
        ]}),
        effective_from="2026-07-01",
    )
    app.publish_policy(reviewed, approval_sha256=reviewed["approval_sha256"])
    suffix = "\nSource: vat\nEffective on: 2026-07-03\nScenario:\nqualifying aid"
    result = app.evaluate_policy_claims({
        "Payment by another person": "Approved policy: paying for a qualifying aid" + suffix,
        "Refund after purchase": "Approved policy: refund after purchase" + suffix,
    })
    assert result["answer_status"] == "partial", [(t["status"], t["text"], t.get("grounding")) for t in result["task_results"]]
    payment, refund = result["task_results"]
    assert payment["policy"]["decision"] == "allow"
    assert payment["grounding"][0]["shine_ok"] is True
    assert result["answer_evidence"][0]["quote"] == quote
    assert refund["status"] == "insufficient_evidence"

    question = "Can my mother claim back the VAT paid on the mobility vehicle?"
    original_ask = app.ask
    baseline = {"answer_status": "insufficient_evidence", "guard_decision": "allow",
                "reply": {"text": "The source does not settle the refund."}}
    app.ask = Mock(side_effect=lambda text, **kwargs: baseline if text == question else original_ask(text, **kwargs))
    plans = [
        {"id": "Payment by another person", "action": ["claim back", "reclaim"], "object": "qualifying mobility aid",
         "topic": "paying for a qualifying aid", "source": "vat", "effective_on": "2026-07-03",
         "approval_sha256": reviewed["approval_sha256"], "rule_ids": ["someone-else-can-pay"],
         "polarity": "positive", "scope": {"actor": "my mother"},
         "assumptions": ["qualifying aid"]},
    ]
    excluded = app.answer_reviewed_blueprint(question, plans)
    assert excluded["answer_status"] == "insufficient_evidence"
    assert excluded["claim_matches"] == [{"id": "Payment by another person", "match_decision": "object_mismatch"}]
    qualified = "Can my mother claim back the VAT paid on the qualifying mobility aid?"
    app.ask = Mock(side_effect=lambda text, **kwargs: baseline if text == qualified else original_ask(text, **kwargs))
    automatic = app.answer_reviewed_blueprint(qualified, plans)
    assert automatic["answer_status"] == "partial"
    assert "If qualifying aid" in automatic["reply"]["text"]
    assert "does not settle the refund" in automatic["reply"]["text"]
    assert automatic["answer_evidence"][0]["quote"] == quote
    from cpu_llm.blueprint_claims import resolve_blueprint_claims
    expanded = {"payload": {"retrieved_passages": [{"chunk_id": "vat-p0001", "excerpt": "Unrelated excerpt."}]}}
    missing_span = resolve_blueprint_claims(app, qualified, plans, baseline=baseline, expanded=expanded)
    assert missing_span["answer_status"] == "insufficient_evidence"
    assert missing_span["reviewed_claims"][0]["answer_evidence"] == []
    wrong_rule = {**plans[0], "rule_ids": ["some-other-rule"]}
    excluded = app.answer_reviewed_blueprint(qualified, [wrong_rule])
    assert excluded["answer_status"] == "insufficient_evidence"
    assert excluded["reviewed_claims"][0]["answer_evidence"] == []


@pytest.mark.parametrize("question, action, obj, topic, quote, outcome", [
    ("Can I hand over management of the account to my brother?", "hand over", "management of the account",
     "direct handover", "You cannot hand over management of the account - only the Court of Protection can appoint a new deputy.",
     "deny"),
    ("Can I use the email as evidence and obtain compensation?", "use", "email as evidence",
     "employment evidence", "Contract terms could be in an offer letter from the employer.", "allow"),
])
def test_typed_blueprint_returns_reviewed_partial(question, action, obj, topic, quote, outcome, tmp_path):
    app, chunks = fixture(tmp_path)
    chunks["guidance-p0001"] = quote
    draft_rule = rule("verified", outcome, "applicable", "guidance-p0001", quote)
    draft_rule["conditions"] = [[]]
    approved = app.draft_policy("guidance", topic, llm_policy_extractor(lambda _: {"rules": [draft_rule]}),
                                effective_from="2026-07-01")
    app.publish_policy(approved, approval_sha256=approved["approval_sha256"])
    normal_ask = app.ask
    app.ask = Mock(side_effect=lambda text, **kwargs: {
        "answer_status": "insufficient_evidence", "guard_decision": "allow",
        "reply": {"text": "The original question remains unresolved."},
    } if text == question else normal_ask(text, **kwargs))
    result = app.answer_reviewed_blueprint(question, [{
        "id": topic, "action": action, "object": obj, "scope": {"actor": "I"}, "polarity": "positive",
        "topic": topic, "source": "guidance", "effective_on": "2026-07-03",
        "approval_sha256": approved["approval_sha256"], "rule_ids": ["verified"],
    }])
    assert result["answer_status"] == "partial"
    assert result["reviewed_claims"][0]["policy"]["decision"] == outcome
    assert result["answer_evidence"][0]["quote"] == quote


def test_gap_resolver_can_resume_a_requested_fact(tmp_path):
    app, chunks = fixture(tmp_path)
    chunks["appeal-p0001"] = "Applicants with a refusal notice can appeal."
    chunks["appeal-p0002"] = "Applicants without a refusal notice cannot appeal."
    allow = rule("allow-notice", "allow", "refusal notice received", "appeal-p0001", chunks["appeal-p0001"])
    deny = rule("deny-no-notice", "deny", "refusal notice received", "appeal-p0002", chunks["appeal-p0002"])
    deny["conditions"][0][0]["value"] = False
    topic = "appeal the decision"
    draft = app.draft_policy("appeal", topic, llm_policy_extractor(lambda _: {"rules": [allow, deny]}),
                             effective_from="2026-07-01")
    app.publish_policy(draft, approval_sha256=draft["approval_sha256"])
    question = "Can I appeal the decision?"
    normal_ask = app.ask
    baseline = {"answer_status": "insufficient_evidence", "guard_decision": "allow",
                "reply": {"text": "The request needs further evidence."}}
    app.ask = Mock(side_effect=lambda text, **kwargs: baseline if text == question else normal_ask(text, **kwargs))
    plans = [{"id": "appeal", "topic": topic, "source": "appeal", "effective_on": "2026-07-03",
              "action": "appeal", "object": "the decision", "scope": {}, "polarity": "positive",
              "fact_questions": {"refusal notice received": "Did you receive a refusal notice?"},
              "approval_sha256": draft["approval_sha256"], "rule_ids": ["allow-notice", "deny-no-notice"]}]

    result = app.answer_reviewed_blueprint(question, plans)
    assert result["answer_status"] == "insufficient_evidence"
    assert result["reply"]["body"] == result["reply"]["text"]
    assert result["policy_gaps"][0]["unknown_facts"] == ["refusal notice received"]
    witnesses = result["policy_gaps"][0]["branch_witnesses"]["refusal notice received"]
    assert [(r["assignment"]["refusal notice received"], r["decision"]) for r in witnesses] == [
        (False, "deny"), (True, "allow"),
    ]
    assert "Did you receive a refusal notice?" in result["reply"]["text"]
    assert result["policy_clarification"]["fact"] == "refusal notice received"
    with pytest.raises(ValueError, match="requested fact"):
        app.resume_policy_gap(question, plans, {"appeal": {"unrelated fact": True}})
    resumed = app.resume_policy_gap(question, plans, {"appeal": {"refusal notice received": False}})
    assert resumed["policy_gaps"] == []
    assert resumed["reviewed_claims_complete"]
    assert baseline["reply"]["text"] not in resumed["reply"]["text"]
    assert resumed["reviewed_claims"][0]["confirmed_facts"] == {"refusal notice received": False}
    assert resumed["reviewed_claims"][0]["policy"]["decision"] == "deny"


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


def test_amendment_changes_outcome_at_effective_date_with_case_facts_held_constant(tmp_path):
    app, chunks = fixture(tmp_path)
    revised = "Unused purchases cannot be returned."
    chunks["store-p0003"] = revised
    first = draft(app)
    app.publish_policy(first, approval_sha256=first["approval_sha256"])

    second = app.draft_policy("store", "returns", llm_policy_extractor(lambda _: {"rules": [
        rule("standard", "allow", "unused", "store-p0001", GENERAL),
        rule("final", "deny", "final sale", "store-p0002", EXCEPTION, "standard"),
        rule("unused-excluded", "deny", "unused", "store-p0003", revised, "standard"),
    ]}), effective_from="2026-08-01")
    app.publish_policy(second, approval_sha256=second["approval_sha256"], supersedes=first["approval_sha256"])

    facts = "unused\nnot final sale"
    before = app.ask(query("2026-07-31", facts))
    after = app.ask(query("2026-08-01", facts))
    assert before["policy"]["decision"] == "allow"
    assert before["policy"]["publication"]["approval_sha256"] == first["approval_sha256"]
    assert after["policy"]["decision"] == "deny"
    assert after["policy"]["publication"]["approval_sha256"] == second["approval_sha256"]
    assert revised in [citation["quote"] for citation in after["answer_evidence"]]

from types import SimpleNamespace
from unittest.mock import Mock

from cpu_llm.access import CallerContext
from cpu_llm.pipeline import Appliance


BASE = (
    "Policy for returns:\n"
    "Rule standard: Allow when all of:\n"
    "- within the return window"
)
EXCEPTION = (
    "- has proof of purchase\n"
    "Rule late: Deny when not within the return window.\n"
    "Exception final-sale overrides standard: Deny when the item is final sale."
)


def appliance(*texts):
    app = object.__new__(Appliance)
    app.tenant_id = "policy-test"
    app.guard = SimpleNamespace(check=Mock(return_value=SimpleNamespace(decision="allow")))
    rows = [dict(document_id=f"store-policy-p{i:04d}", chunk_text=text)
            for i, text in enumerate(texts, 1)]
    app.index = SimpleNamespace(strict_source_rows=Mock(return_value=(rows, 123)))
    return app


def request(*facts):
    return "Policy: returns\nSource: store-policy\nScenario:\n" + "\n".join(facts)


def test_policy_binds_cross_chunk_list_and_override():
    app = appliance(BASE, EXCEPTION)
    result = app.ask(request("within the return window", "has proof of purchase", "the item is final sale"),
                     as_of=123)
    assert result["answer_status"] == "derived_inference"
    assert result["policy"]["decision"] == "deny"
    assert result["policy"]["branches"][0]["governing_rules"] == ["final-sale"]
    assert result["policy"]["as_of"] == 123
    app.index.strict_source_rows.assert_called_once_with({"store-policy-p"}, as_of=123, max_rows=128)
    for span in result["answer_evidence"]:
        text = {"store-policy-p0001": BASE, "store-policy-p0002": EXCEPTION}[span["document_id"]]
        assert text[span["start"]:span["end"]] == span["quote"]
        assert len(span["chunk_sha256"]) == 64


def test_only_a_material_unknown_prompts_clarification():
    app = appliance(BASE, EXCEPTION)
    unclear = app.ask(request("within the return window", "has proof of purchase"))
    assert unclear["answer_status"] == "needs_clarification"
    assert unclear["policy"]["decisive_unknowns"] == ["the item is final sale"]
    late = app.ask(request("not within the return window"))
    assert late["answer_status"] == "derived_inference"
    assert late["policy"]["decision"] == "deny"


def test_any_list_does_not_become_an_unconditional_rule():
    app = appliance("Policy for returns:\nRule r1: Allow when any of:\n- has email receipt",
                    "- has paper receipt")
    absent = app.ask(request("not has email receipt", "not has paper receipt"))
    assert absent["answer_status"] == "insufficient_evidence"
    unknown = app.ask(request("not has email receipt"))
    assert unknown["answer_status"] == "needs_clarification"
    assert unknown["policy"]["decisive_unknowns"] == ["has paper receipt"]
    assert {branch["decision"] for branch in unknown["policy"]["branches"]} == {"allow", "insufficient"}
    present = app.ask(request("has paper receipt"))
    assert present["policy"]["decision"] == "allow"


def test_unordered_conflict_and_nested_exception():
    text = "Policy for returns:\nRule r1: Allow always.\nRule r2: Deny always."
    assert appliance(text).ask(request())["answer_status"] == "conflicting"
    chain = (
        "Policy for returns:\nRule base: Allow always.\n"
        "Exception first overrides base: Deny always.\n"
        "Exception second overrides first: Allow always."
    )
    result = appliance(chain).ask(request())
    assert result["policy"]["branches"][0]["governing_rules"] == ["second"]


def test_unknown_policy_clauses_and_invalid_overrides_stop_execution():
    for text in (
        "Policy for returns:\nRule base: Allow always.\nSubject to restrictions in Section 2.",
        "Policy for returns:\nException a overrides b: Allow always.",
        "Policy for returns:\nException a overrides b: Allow always.\nException b overrides a: Deny always.",
    ):
        assert appliance(text).ask(request())["answer_status"] == "unsupported"


def test_partial_source_permissions_and_strict_mode_skip_policy_scan():
    app = appliance(BASE, EXCEPTION)
    caller = CallerContext.make(app.tenant_id, "reader", {"store-policy-p0001"})
    assert app.ask(request(), caller=caller)["answer_status"] == "insufficient_evidence"
    assert app.ask(request(), strict_evidence=True)["answer_status"] == "unsupported"
    app.index.strict_source_rows.assert_not_called()


def test_conflicting_facts_request_clarification_and_blocked_query_skips_scan():
    app = appliance(BASE, EXCEPTION)
    result = app.ask(request("the item is final sale", "the item is final sale = false"))
    assert result["answer_status"] == "needs_clarification"
    assert "conflicting" in result["reply"]["text"]
    app.index.strict_source_rows.reset_mock()
    app.guard.check.return_value = SimpleNamespace(decision="block")
    assert app.ask(request())["answer_status"] == "blocked"
    app.index.strict_source_rows.assert_not_called()

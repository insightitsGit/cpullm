import pytest

from cpu_llm.claim_applicability import match_claim, validate_claim_plan


def test_import_plan_rejects_outbound_gift_and_unknown_destination():
    plan = validate_claim_plan({
        "id": "import", "topic": "import duty", "source": "customs", "effective_on": "2026-12-04",
        "action": "pay", "object": "gift", "polarity": "positive", "scope": {"destination": ["UK", "United Kingdom"]},
        "approval_sha256": "a" * 64, "rule_ids": ["uk-import"],
    })
    blueprint = {"subject": "I", "action": "pay", "action_meaning": "pay", "object": "customs duty for the gift"}
    assert match_claim("I am sending the gift from the UK to South Africa.", blueprint, plan) == "destination_unverified"
    assert match_claim("I am sending a gift.", blueprint, plan) == "destination_unverified"
    assert match_claim("I am sending the gift from South Africa to the UK.", blueprint, plan) == "matched"


@pytest.mark.parametrize("changes, expected", [
    ({"subject": "seller"}, "actor_unverified"),
    ({"object": "the registered farm before purchase"}, "timing_unverified"),
    ({"action": "not update"}, "polarity_mismatch"),
    ({"object": "the registered farm or the nearby depot after purchase"}, "object_mismatch"),
])
def test_actor_timing_negation_and_compound_objects_are_checked(changes, expected):
    plan = validate_claim_plan({
        "id": "update", "topic": "registration", "source": "land", "effective_on": "2026-12-04",
        "action": "update", "object": "registered farm", "polarity": "positive",
        "scope": {"actor": "buyer", "timing": "after purchase"},
        "approval_sha256": "a" * 64, "rule_ids": ["land-update"],
    })
    blueprint = {"subject": "buyer", "action": "update", "action_meaning": "update",
                 "object": "the registered farm after purchase", **changes}
    assert match_claim("", blueprint, plan) == expected


def test_reviewed_aliases_keep_employment_evidence_distinct_from_compensation():
    plan = validate_claim_plan({
        "id": "contract evidence", "topic": "employment evidence", "source": "employment",
        "effective_on": "2026-12-04", "action": ["use", "present"],
        "object": ["email as evidence", "offer letter as evidence"],
        "polarity": "positive", "scope": {}, "approval_sha256": "a" * 64,
        "rule_ids": ["offer-letter-evidence"],
    })
    blueprint = {"subject": "I", "action": "present", "action_meaning": "present",
                 "object": "the offer letter as evidence and obtain compensation"}
    assert match_claim("", blueprint, plan) == "matched"
    assert match_claim("", {**blueprint, "action": "claim", "action_meaning": "claim",
                            "object": "compensation"}, plan) == "action_mismatch"


def test_limited_rule_does_not_match_a_universal_request():
    plan = validate_claim_plan({
        "id": "relief", "topic": "relief", "source": "vat", "effective_on": "2026-12-04",
        "action": "qualify", "object": "VAT relief", "polarity": "positive", "scope": {},
        "approval_sha256": "a" * 64, "rule_ids": ["limited-relief"],
    })
    blueprint = {"subject": "all mobility vehicles", "action": "qualify",
                 "action_meaning": "qualify", "object": "for VAT relief"}
    assert match_claim("", blueprint, plan) == "quantifier_mismatch"

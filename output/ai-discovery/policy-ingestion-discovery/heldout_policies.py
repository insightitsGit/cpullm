"""Synthetic policies and reference decisions written before model execution.

The generator sees the policy clauses and fact vocabulary. The reference
functions are kept out of its prompts and provide the pilot's behavioral oracle.
"""


def binary(allowed):
    return "allow" if allowed else "deny"


POLICIES = (
    (
        "equipment-loan",
        ("member", "trained", "supervised", "suspended"),
        (
            "Equipment loans are allowed only for members who have completed training or are supervised. Membership is required in either case.",
            "A suspended borrower must be denied even if all other conditions are met.",
            "Equipment loans outside those conditions are denied.",
        ),
        lambda member, trained, supervised, suspended: binary(member and (trained or supervised) and not suspended),
    ),
    (
        "return-credit",
        ("verified purchase", "within return window", "final sale", "defective"),
        (
            "Refunds require a verified purchase and a request within the return window.",
            "Final-sale purchases do not qualify unless the item is defective. The defect exception does not waive the purchase verification or timing requirements.",
            "All requests that do not satisfy those requirements are denied.",
        ),
        lambda purchase, within, final, defective: binary(purchase and within and (not final or defective)),
    ),
    (
        "travel-grant",
        ("registered researcher", "domestic trip", "accessible request", "funds available"),
        (
            "A travel grant requires a registered researcher and available funds.",
            "Domestic trips qualify under those requirements. A trip abroad qualifies only when it is an accessibility request and the same requirements are met.",
            "All other applications are denied.",
        ),
        lambda registered, domestic, accessible, funds: binary(registered and funds and (domestic or accessible)),
    ),
    (
        "archive-release",
        ("public collection", "release consent", "identity verified", "sealed"),
        (
            "Release from a public collection requires a verified identity. Release from any other collection requires both a verified identity and release consent.",
            "A sealed record may not be released, regardless of consent or collection status.",
            "Other releases that do not meet the stated conditions are denied.",
        ),
        lambda public, consent, verified, sealed: binary(verified and (public or consent) and not sealed),
    ),
    (
        "renewal-rebate",
        ("active account", "first renewal", "campaign valid", "prior rebate"),
        (
            "A rebate is allowed on a first renewal only while the campaign is valid and the account is active.",
            "An account that has received a rebate before must be denied.",
            "These conditions must all be satisfied. Other applications are denied.",
        ),
        lambda active, first, campaign, prior: binary(active and first and campaign and not prior),
    ),
    (
        "overnight-access",
        ("authorized employee", "night shift", "emergency callout", "badge revoked"),
        (
            "Authorized employees can enter overnight when assigned a night shift.",
            "An emergency callout permits an authorized employee to enter overnight without a night shift assignment.",
            "A revoked badge always blocks entry. Entry is denied outside the permitted conditions.",
        ),
        lambda authorized, shift, emergency, revoked: binary(authorized and (shift or emergency) and not revoked),
    ),
    (
        "replacement-supplement",
        ("discontinued model", "damage documented", "registered owner", "fee paid"),
        (
            "This supplemental rule denies a replacement for a discontinued model when damage is undocumented.",
            "This supplement does not establish eligibility in any other case. Ownership registration and fee payment do not change this particular exclusion.",
        ),
        lambda discontinued, documented, owner, paid: "deny" if discontinued and not documented else "insufficient",
    ),
    (
        "booking-waiver",
        ("approved event", "room available", "partner organization", "unpaid balance"),
        (
            "An approved event may be booked while a room is available, provided the organizer has no unpaid balance.",
            "A partner organization may book despite an unpaid balance. Event approval and room availability are still required.",
            "Other bookings are denied.",
        ),
        lambda approved, available, partner, balance: binary(approved and available and (partner or not balance)),
    ),
)

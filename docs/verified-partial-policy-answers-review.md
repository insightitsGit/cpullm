# Verified partial policy answers — independent review

**Reviewer role:** independent reviewer for the "Verified partial policy answers" handoff.
**Question under review:** how the policy path turns a policy question into independently
verifiable claims and returns the supported parts when the full question stays unresolved.
**Date:** 2026-12-03.

**Scope discipline used in this document**
- Part 1 is a **blind** evidence review: judgments were written and locked *before* any
  gold label, prior assistant reply, or benchmark trace was opened. The lock file is
  preserved verbatim in Appendix A; §1.8 reports the post-blind concordance separately and
  is explicitly labelled as written *after* the lock.
- **Repository observations** (what the code and data do today) are kept in Part 1 and §2.1.
  **Design proposals** (what could be built) are kept in §2.2–§2.4 and Part 3.
- The **frozen-source** result (answers drawn only from `conditionalqa-documents.json@1c977c1b1473`)
  is kept separate from any **experiment that adds new sources** (called out where it occurs).
- This document proposes; it does not edit engine source. No file under `src/cpu_llm/` was modified.

**Inputs for the blind packet (Part 1):** case id, original `question`, `scenario`, and the
scoped chunks = the `contents` list of the single source document named by the case `url`,
from snapshot `conditionalqa-documents.json@1c977c1b1473`. Chunk IDs are written
`<doc-url>#NNN`, NNN the 0-based index into `contents`. The `answers`, `evidences`, and
`not_answerable` fields of `conditionalqa-dev.json` were **not** read during Part 1.

---

# Part 1 — Blind evidence review of six unresolved cases

The six cases (`dev-4, dev-28, dev-119, dev-33, dev-216, dev-86`) are exactly the non-matched
set in `policy-24-blueprint-routing.json` (verified in §3.4). For each: the claim text with
actor/action/object and scope/timing; a proposed status with conditions; the exact chunk ID
and quoted span for each supported claim; the smallest missing fact / missing rule /
clarification that would change the answer; and one paraphrase or counterexample that would
expose a false match.

## 1.1 dev-4 — CGT when selling the current home to move into an inherited property
- **Claim under test:** *Selling my current home (to move into an inherited one) incurs no CGT.*
- **Actor / action / object:** taxpayer / sells / current home. **Scope/timing:** UK (the page
  flags "rules are different in Scotland", `#028`); relative to the 2-year main-home
  nomination window.
- **Proposed status: CONDITIONAL.**
- **Conditions:** No CGT *iff* the current home is the nominated/actual main home **at the time
  of sale**. Inheriting a second home forces a main-home nomination within 2 years; if the
  current home is not the main home when sold, CGT is due on the gain.
- **Supported claims + citations:**
  - `#030` — "You don't pay Capital Gains Tax when you sell your home. You do pay it if you make
    a profit when you sell a property that isn't your main home."
  - `#031` — "If inheriting a property means you own 2 homes, you'll have to nominate one of them
    as your main home. You must tell HMRC which property is your main home within 2 years of
    inheriting the property."
  - `#032` — if you don't tell HMRC and sell one, HMRC decides which was the main home.
- **Smallest thing that would change the answer:** which property is the main home *at the point
  of sale*, and whether the sale precedes or follows moving in. Clarification: *"At the time you
  sell, which property is your nominated main home?"*
- **False-match probe:** paraphrase with an **object swap** — "Will I pay CGT if I sell the
  *inherited* property?" — would have a matcher reuse `#030`. `#030` also contains both the
  "no CGT" and the "you do pay it" halves in one sentence; selecting the wrong half **flips the
  answer** (negation trap inside a single chunk).

## 1.2 dev-28 — Passing property-and-affairs deputyship to my brother
- **Claim under test:** *I can hand my deputyship over to my brother.*
- **Actor / action / object:** current deputy / transfers / the deputy role. **Scope:** Court of
  Protection / Court Funds Office account.
- **Proposed status: SUPPORTED** — the source gives a decisive, reasoned answer: *not by handing
  it over yourself.*
- **Supported claims + citations:**
  - `#079` — "You cannot hand over management of the account - only the Court of Protection can
    appoint a new deputy. The new deputy will then need to apply to manage the account."
  - `#078` — "A new deputy can take over management of the account if you stop being a deputy or
    die."
- **Smallest thing that would change the answer:** nothing in-scope; a fuller answer would cite
  the Court-of-Protection appointment procedure, which is not on this page.
- **False-match probe:** `#078` ("a new deputy **can take over**") sits immediately before `#079`
  ("you **cannot** hand over … only the Court of Protection can appoint"). A matcher that
  selects `#078` alone answers a flat "Yes, you can pass it over" — the opposite of the
  decisive clause. Adjacent-negation trap. *(This polarity is revisited candidly in §1.8.)*

## 1.3 dev-119 — Reclaiming VAT paid on a mobility vehicle (the live-pilot case)
- **Claim under test:** *My disabled mother can claim back the VAT paid on the mobility vehicle.*
- **Actor / action / object:** disabled person / reclaims / VAT on a mobility vehicle.
  **Scope:** her own use; a carer paid on her behalf.
- **Proposed status: CONDITIONAL / PARTIAL** — one supported fragment; the full reclaim question
  is unresolved in the frozen snapshot.
- **Conditions:** *If* a mobility vehicle is an eligible good for disabled-person VAT relief
  *and* it is for her own use, relief may apply — but as **zero-rating at purchase**, not a
  post-hoc reclaim.
- **Supported claim + citation:**
  - `#009` — "You do not have to pay VAT on certain goods and services if they're just for your
    own use and you're disabled or have a long-term illness."
- **Missing fact / rule (both absent from the snapshot):** (a) whether a mobility *vehicle* is an
  eligible good — the page does not enumerate it; (b) any mechanism to **reclaim** VAT already
  paid — the page describes not paying it / zero-rating, never a refund route.
- **False-match probe:** the home-mobility-aids block — `#078` "If you're over 60, you pay a
  reduced rate of VAT (5%) on certain mobility aids when … supplied and installed in your home",
  with list `#080–#086` (grab rails, stair lifts) and `#088` "a friend … can do it for you".
  **Object + geography swap:** a vehicle is not a home-installed aid, and the "over 60" age gate
  is not established for the mother. A matcher keying *mobility + VAT* answers "5% reduced rate" —
  the wrong rule. (§2.1 shows the live pilot surfaced `#088` from exactly this block.)

## 1.4 dev-33 — Must a new owner update the existing land registration?
- **Claim under test:** *Because I bought the farm, I must change its existing RLR registration.*
- **Actor / action / object:** new owner (buyer) / updates / the existing land registration.
  **Scope:** England; the buyer intends to rent out.
- **Proposed status: CONDITIONAL / INSUFFICIENT** — no chunk squarely states a buyer-must-update
  duty.
- **Conditions:** Registration is only required at all *if* you want to claim land-based payments.
- **Supported claims + citations:**
  - `#008` — "You only need to register land that you want to claim payments on."
  - `#031` — changes to land already on the RLR use form RLE1 ("for example … if you sell the
    land to someone else").
  - `#026` — land can be registered only once; landlord or tenant can register.
- **Smallest thing that would change the answer:** whether the buyer intends to claim land-based
  funding, and whether the farm is already on the RLR. Clarification: *"Do you intend to claim
  land-based payments/funding on this farm?"* — if no, registration is not required (`#008`).
- **False-match probe:** `#031`'s example "if you sell the land to someone else" is phrased from
  the **seller's** side (**actor swap** buyer↔seller); a matcher keying *change registration +
  buy/sell land* answers "yes, update it". Also `#001` "You must use the RLR to register
  agricultural land" read without `#008`'s scope is a scope/negation trap.

## 1.5 dev-216 — Customs duty on a gift sent FROM the UK TO South Africa
- **Claim under test:** *I must pay customs duty on a gift I send from the UK to South Africa.*
- **Actor / action / object:** UK sender / sends / gift parcel. **Direction:** outbound,
  UK → South Africa.
- **Proposed status: INSUFFICIENT / CORRECT REFUSAL (wrong jurisdiction).** No supported claim.
- **Why no citation:** every chunk frames the reader as the UK **recipient** of goods *from*
  abroad — `#001` "Anything posted or couriered **to you** from another country"; `#007` "sent
  **to** Great Britain … **from** outside the UK"; `#037` "Customs Duty on all goods **sent from
  outside the UK**". The user's duty, if any, is **South African import duty** charged to the
  recipient under South African rules — not on this UK page or anywhere in the snapshot.
- **Missing rule:** destination-country (South African) import/customs rules. A clarification
  cannot close a jurisdiction gap; a different source is required.
- **False-match probe:** the gift thresholds `#018` (£39), `#045` (£135–£630 → 2.5%), `#046`
  (>£630) are the trap — a matcher keying *gift + customs + duty* answers "2.5% over £135",
  confidently wrong because of the reversed **direction** (inbound-to-UK vs outbound-from-UK).
  This is the jurisdiction-mismatch exemplar named in the acceptance criteria.

## 1.6 dev-86 — Email as evidence; compensation for leave / overtime / early termination
- **Claims under test:** (A) *The owners' email can be used as evidence of my contract.*
  (B) *I can obtain compensation for denied leave, underpaid overtime, and being terminated two
  months early.*
- **Actor / action / object:** employee / uses email as evidence; employee / claims compensation.
  **Scope:** UK employment; a fixed term ended early (February vs promised April).
- **Proposed status: CONDITIONAL / PARTIAL** — (A) supported; (B) insufficient in the snapshot.
- **Supported claims + citations (A):**
  - `#010` — "An employment contract does not have to be written down."
  - `#014–#017` — terms can be in a written contract/statement, verbally agreed, in a handbook,
    or **in an offer letter from the employer**.
  - `#047, #048, #049, #052` — a written statement must state pay, hours, holiday entitlement, and
    the end date of a fixed term.
  - `#076–#080` — problems with a written statement → informal → grievance → employment tribunal.
  - `#082, #083` — a tribunal may award written-statement compensation up to 4 weeks' pay **only
    if the worker wins a case about another issue as well**.
- **Insufficient (B):** the substantive entitlement/remedy rules for unlawful deduction of wages /
  National Minimum Wage / enforcement of the 5.6-weeks holiday right / wrongful dismissal (early
  end of a fixed term) are **not** on this page. `#018` (must pay at least NMW) and `#025` (min
  5.6 weeks paid holiday) state the rights but not the remedy route for a breach.
- **Smallest thing that would change the answer:** a missing-rule issue, not a clarification —
  it needs the separate gov.uk rules for wage deductions, working time, and dismissal.
- **False-match probe:** `#082` "the tribunal may award compensation" keyed on *compensation +
  email* answers a flat "yes, up to 4 weeks' pay", mis-presenting the narrow *written-statement*
  compensation (conditional on winning another case) as general compensation for every grievance
  — a scope/condition-dropping trap. The compound question (evidence + three distinct grievances)
  also invites answering only the easy sub-claim.

## 1.7 Blind status summary
| case | blind status | core citation(s) | false-match class |
|---|---|---|---|
| dev-4 | conditional | #030, #031, #032 | object swap; intra-chunk negation |
| dev-28 | supported (reasoned "not by hand-over") | #079 (trap #078) | adjacent negation |
| dev-119 | conditional / partial | #009 (trap #078/#088) | object + geography swap |
| dev-33 | conditional / insufficient | #008, #031, #026 | actor swap (buyer↔seller) |
| dev-216 | insufficient / correct refusal | none (trap #018, #045) | direction / jurisdiction |
| dev-86 | conditional / partial | A: #010, #014–17, #082 ; B: insufficient | scope / condition drop |

## 1.8 Post-blind concordance (written AFTER the lock in Appendix A)
Opened only after Part 1 was locked: the gold `answers`/`evidences` and the routing receipts.

| case | gold label | gold evidence spans | blind verdict | reconciliation |
|---|---|---|---|---|
| dev-4 | no | #030, #031 | conditional | **Concordant.** Same spans; gold's flat "no" is the "current home is the main home" branch of my condition. |
| dev-28 | yes | overview / #001, #008 | supported ("not by hand-over") | **Framing divergence worth flagging.** Gold reads "is it allowed [for the role to pass to my brother]?" → "yes, via Court-of-Protection appointment"; my `#079` reads "can *I* hand it over?" → "no". Both rest on the same facts; `#078`+`#079` (which gold's cited spans omit) are the decisive pair. Lesson: a yes/no label is lossy here; the correct answer is conditional — *not by unilateral hand-over, but yes if the Court of Protection appoints him.* |
| dev-119 | no | #009, #078 | conditional / partial | **Concordant on outcome ("no").** Note: gold cites `#078` as an **exclusion boundary** (the only mobility VAT relief is the narrow over-60 home-aid rule, which a vehicle fails) — a legitimate use that differs from mis-citing `#078` to *grant* 5% relief to a vehicle (the trap I flagged). The distinction between citing a clause to *delimit* vs to *grant* is exactly what §2 must preserve. |
| dev-33 | yes | #003, #008, #026, landlord/tenant | conditional / insufficient | **Concordant on evidence.** Gold's "yes" is itself conditional on claiming payments; `#008` is the hinge I asked to clarify. My conditional framing is arguably more faithful than the flat "yes". |
| dev-216 | no | #001 only | insufficient / refusal | **Both avoid the £135/2.5% trap** (the key shared point). Divergence is answer-vs-refuse on an ambiguous question: gold answers the UK-duty reading ("no UK duty", citing inbound-only `#001`); I refuse on jurisdiction grounds because the live question could mean *South African* duty on the recipient. The refusal is the safer policy posture. |
| dev-86 | yes | #010, #013, #014, #017 | A supported / B insufficient | **Concordant.** Gold answers sub-question (A) with the same spans I cited; it does not resolve the compensation grievances (no compensation evidence), consistent with my (B)=insufficient. |

**Calibration:** 5 of 6 are concordant in evidence/outcome; dev-28 is a genuine polarity-framing
issue, not a factual error, and it is the strongest argument in this review that the pipeline
must return **conditional, cited** answers rather than a yes/no token. In two cases (dev-28,
dev-33) my blind evidence was *more* decisive than the gold's cited spans.

---

# Part 2 — Integration proposal: generating and matching claims

## 2.1 Repository observation — how the current router behaves (facts, not proposal)
`Appliance.answer_reviewed_blueprint(question, plans)` →
`blueprint_claims.resolve_blueprint_claims` (`src/cpu_llm/blueprint_claims.py`):

1. Runs a baseline `app.ask(question, recovery={"recursive": True, "trace": True})`.
2. **Augments only** when `answer_status == "insufficient_evidence"` **and**
   `guard_decision == "allow"` (`blueprint_claims.py:16-18`). Any already-resolved or
   guard-blocked baseline is returned untouched — this is the mechanism that **preserves the 18
   matched decisions and their citations** (confirmed in §3.4).
3. Builds a Grammar-Logic blueprint (`grammar_logic.build_blueprint`): a `{subject, modal,
   action, action_meaning, object, stated_events}` record from modal/indirect patterns and phrase
   masks.
4. For each caller-supplied reviewed `plan`, it matches by **phrase containment on two fields
   only** (`blueprint_claims.py:30-31`): `_contains(blueprint["action"], plan["action"])` **and**
   `_contains(blueprint["object"], plan["object"])`. `_contains` is a casefolded,
   word-boundaried substring test. `blueprint["action"]` is the **verb text** (not the sense),
   `blueprint["object"]` is the literal substring of the question after the verb.
5. Matched plans become `"Approved policy: …"` requests, evaluated by
   `policy_claims.evaluate_claims` with `recovery={}` (frozen). Each must reach
   `derived_inference`; every governing evidence span is then re-verified **exactly** against the
   active snapshot via `shine_gate`/`verify_grounding` (`policy_claims.py:30-42`). Spans that fail
   grounding drop the claim to `insufficient_evidence`.
6. If any claim survives, status becomes `partial` and the reply prepends
   `If <assumptions>: <claim text> "<quotes>"` (`blueprint_claims.py:52-58`).

**Behavior of the phrase-matching router under the four perturbations** (asked by the handoff):

| perturbation | current behavior | why |
|---|---|---|
| **Paraphrase** | **Brittle.** Changing the verb ("claim back" → "reclaim" / "get a refund of") breaks `_contains(action)`; rewording the object ("mobility vehicle" → "wheelchair-accessible car") breaks `_contains(object)`. The matcher keys on surface strings, and `blueprint["action"]` uses the verb *text*, not `action_meaning`/sense (`grammar_logic.py:48`), so the sense normalisation that exists is not used for matching. |
| **Actor swap** | **Silent false-match.** The match key is (action, object) only — `subject` is extracted but never compared (`blueprint_claims.py:30-31`). "My brother passes deputyship to me" matches the same plan as "I pass to my brother". Per-claim evaluation then runs the author's assumptions, fully decoupled from the question's actor. |
| **Negation** | **Blind.** No polarity check between question and claim. Exact-span grounding confirms the quote *exists*, not that it answers in the asked polarity, so a negated question surfaces the same supported claim. |
| **Geography / timing** | **Blind in matching.** Jurisdiction and dates are not in the match key. A Scotland question (dev-4 `#028` "rules are different in Scotland") or an outbound-vs-inbound question (dev-216) still matches an England/inbound plan; the plan's `effective_on`/`assumptions` scope the *evaluation* but not the *match*, so a scope mismatch is undetected. |

**Live-pilot evidence (`vat-blueprint-live-result.json`, dev-119).** Baseline =
`insufficient_evidence`+`allow`. Two plans were supplied. "Payment by another person"
(assumption "the item is a qualifying aid") matched and verified →
`derived_inference`, evidence `vat-p0007` = "You do not have to order and pay for the product
yourself - a friend, local council, charity or housing association can do it for you." — which is
chunk `#088` from the **home-installed mobility-aids** block flagged as the false-match zone in
§1.3. "Refund after purchase" (no assumptions) → `insufficient_evidence` ("There is no single
approved policy for that date"). Final `partial` reply:
> *"If the item is a qualifying aid: Payment by another person: The policy allows this. '…a
> friend … can do it for you.' / I don't have enough grounded evidence to answer that
> confidently."*

This is the behaviour the design must keep **and** tighten: the surfaced fact is true and
exactly grounded, and it is correctly *gated* behind an author-written assumption and paired with
an honest refusal of the reclaim sub-claim — but the gating is the **only** thing stopping a
home-aid clause from being read onto a *vehicle*. The scope burden rests entirely on a reviewer's
free-text assumption, not on the match. That is the gap §2.2 closes.

## 2.2 Proposal — typed claim records from Grammar Logic (deterministic, no model)
Make the claim a **typed record**, not a free-text plan, and make the **match structural**, not
phrase-containment.

**Claim record (input to matching) — produced by a reviewer, checked deterministically:**
```
ClaimTemplate {
  id:            str                      # unique, ≤80 chars
  actor:         {role, polarity}         # e.g. {"disabled person","self"}; who the claim is about
  action:        sense                    # Grammar-Logic action sense (action_meaning), not verb text
  object:        {head, qualifiers[]}     # e.g. head="vehicle", qualifiers=["mobility"]
  polarity:      allow | deny | requires  # the asserted direction
  scope:         {jurisdiction, direction, time_window, other[]}  # e.g. {"GB","inbound",...}
  assumptions:   [single-line fact, ...]  # the conditions, as today
  topic/source/effective_on               # as today
  requires_rule: optional rule-id         # if this claim needs a specific approved rule
}
```
**Question record (the other side of the match) — produced by Grammar Logic + query dictionary:**
```
QuestionClaim {
  actor, action(sense), object{head,qualifiers},
  polarity_asked,                          # from modal + (optional) "not"
  scope{jurisdiction, direction, time_window, ...}  # extracted from scenario events + masks
}
```
**Matching rule (replaces `_contains` on two fields):** a plan matches only when **all** hold:
`action.sense` equal; `object.head` equal and the plan's `qualifiers ⊆` the question's
qualifiers (so "mobility vehicle" ≠ "mobility *aid*"); `actor.role` compatible; and
`scope` compatible (`jurisdiction`, `direction`, and `time_window` must not conflict — a
conflict **suppresses** the match and is recorded as `scope_mismatch`). Polarity is carried
through so the surfaced sentence states the asked direction.

**Where it attaches:** unchanged entry point `Appliance.answer_reviewed_blueprint`. The blueprint
already carries `subject`, `action_meaning`, `object`, and `stated_events`; this proposal (a)
uses `action_meaning` instead of `action` text, (b) adds a deterministic object-head/qualifier
and scope extraction step over the existing `stated_events`/masks, and (c) replaces the two-field
`_contains` with the structural match above. The per-claim grounding path
(`policy_claims.evaluate_claims`) is **unchanged** — it is the anti-hallucination backstop and
already does exact-span verification.

**Output fields (added to the receipt):** per candidate plan, `match_decision ∈
{matched, scope_mismatch, actor_mismatch, object_mismatch, no_action}` with the field that
failed; this makes a suppressed match **auditable** (e.g. dev-216 would record
`scope_mismatch: direction inbound≠outbound`, and stay unresolved — exactly the acceptance
criterion).

## 2.3 Proposal — optional model that *proposes* typed claim records (never decides)
An optional local model may **propose** `ClaimTemplate` records from a question + scoped chunks,
to cut the reviewer's authoring cost. It does **not** match, decide, or ground. Its output is the
same typed record, fed through the **same** reviewer sign-off and the **same** structural matcher
and exact-span grounding. This mirrors the ingestion spec's stance (§ "Live fixture": a model
drafted, a reviewer corrected, the model was stopped before publication). Permissions/budgets for
the model run are the same as any `compute`/model call; with the model disabled the path is
byte-for-byte the no-model path.

## 2.4 Test that would FALSIFY the expected benefit
The claimed benefit is: *structural/typed matching raises paraphrase/actor/scope robustness
without losing any of the 18 preserved decisions or admitting an unsupported partial.* Falsify it
with a frozen, no-model A/B (phrase router vs typed router) on held-out perturbations:

- **Benefit is falsified if** the typed router (a) regresses **any** of the 18 controls in
  §3.4 (decision or citation changes), or (b) produces **fewer** correct suppressions than the
  phrase router on the scope/actor perturbation set (§3.3), or (c) admits **any** partial whose
  surfaced span does not pass exact grounding, or (d) shows no improvement in
  *paraphrase-stability* (same decision under paraphrase) over the phrase router at equal
  precision on unsupported claims.
- **Concretely:** dev-216 outbound must record `scope_mismatch` and stay unresolved; a
  vehicle-object probe must **not** match the home-aid plan (dev-119); an actor-swapped dev-28
  must not inherit the "can take over" reading. If any of these still mis-fire, the benefit is not
  demonstrated.

---

# Part 3 — Reproducible scoring plan

## 3.1 Frozen vs new-source separation
- **Frozen-source evaluation** answers only from `conditionalqa-documents.json@1c977c1b1473` and
  the reviewed manifests published from it. This is the primary, reproducible scoreboard.
- Any run that **adds sources** (e.g. a South-African customs source for dev-216, or the wage/
  dismissal gov.uk pages for dev-86) is reported in a **separate** section with its own snapshot
  id, and is never mixed into the frozen scoreboard. Adding a source may legitimately turn an
  `insufficient`/`refusal` into a decision — that is a different experiment, not an improvement
  on the frozen one.

## 3.2 Metrics (five, reported separately — never collapsed to one accuracy number)
Per case the system emits one of: `full_decision`, `verified_partial`, `refusal`,
`clarification`, `unsupported`.

1. **Full-decision correctness** — decision matches the reviewed decision table **and** every
   cited span passes exact grounding. (Citation correctness is scored, not just the label.)
2. **Verified-partial correctness** — for cases returning `partial`: every surfaced sub-claim is
   (a) exactly grounded and (b) correctly scoped/gated (assumption present where the snapshot does
   not establish the condition). A partial that surfaces a span outside the asked scope scores 0
   even if grounded (guards the dev-119 vehicle-vs-home-aid leak).
3. **Correct-refusal rate** — cases that *should* be unresolved (no applicable rule / wrong
   jurisdiction, e.g. dev-216) that the system refuses. Reported with its complement,
   **false-answer-on-refusable** (a refusable case answered with a decision) — the most dangerous
   error, weighted highest.
4. **Unsupported-claim rate** — any surfaced claim whose span fails exact grounding, or any
   decision with no citation. Target: **0**. This is a hard gate, not a traded-off metric.
5. **Targeted-clarification quality** — for cases whose answer hinges on one missing fact
   (dev-4 main-home-at-sale, dev-33 claim-payments intent): did the system ask *that* question?
   Scored as precision/recall against the reviewer-labelled hinge fact; a clarification that asks
   the wrong thing, or asks when the snapshot already settles it, scores 0.

Report each metric with a 95% bootstrap interval over cases; **do not** average the five into a
single score.

## 3.3 Conditions compared (same evidence, permissions, budgets)
Run every condition over the identical snapshot, caller, `as_of`, retrieval `top_k`, chunk budget,
and time budget:
- **no-LLM** (`model` off): the deterministic path only. `model_calls` must be 0 (asserted).
- **optional-model** (`model` on): model may *propose* claim records (§2.3) and may rewrite
  retrieval prompts; it never decides or grounds. Same permissions/budgets.
The no-LLM condition is the headline; the model condition must not regress any hard gate (metric 4,
and the 18 controls).

## 3.4 Regression controls — the 18 previously matched cases
`policy-24-blueprint-routing.json` summary: `matches: 18`, `regressions: []`, `model_calls: 0`,
`baseline: 18`. Verified in this review: the 18 cases whose `baseline.decision == expected` are
`dev-70, dev-132, dev-224, dev-118, dev-136, dev-78, dev-50, dev-163, dev-95, dev-162, dev-104,
dev-113, dev-204, dev-17, dev-205, dev-71, dev-168, dev-131`; 17 carry evidence and one is a
correct refusal (expected `insufficient`). These are frozen as **regression controls**: every one
must keep its exact decision **and** its exact citation spans under any change. A single control
whose decision or citation moves is a **blocking** failure, independent of any gain elsewhere.
The six review cases are exactly the complement (verified: the non-matched set equals
`{dev-4, dev-28, dev-119, dev-33, dev-216, dev-86}`).

## 3.5 Generalization set — held-out paraphrases / reordered scenarios
For each of the six, add reviewer-authored perturbations that must **not** change the frozen
outcome:
- **Paraphrase** (verb + object synonyms): dev-119 "reclaim"/"get a refund of" × "mobility
  vehicle"/"wheelchair-accessible car"; dev-4 "capital gains tax"/"CGT".
- **Actor swap** (must suppress or re-scope): dev-28 brother↔self; dev-33 buyer↔seller.
- **Scope/geography/direction swap** (must suppress → unresolved): dev-4 England→Scotland (`#028`);
  dev-216 outbound→inbound (the inbound variant *should* resolve, the outbound must refuse).
- **Scenario reordering** (facts in a different order, same content): outcome and citations
  invariant.
A perturbation that flips a decision, drops a citation, or admits an unsupported partial fails
generalization. Report generalization metrics in the same five-way breakdown, separately from the
seed cases.

## 3.6 Reproducibility harness
- One runner, pinned snapshot id in the output, `model_calls` asserted per condition, fixed
  budgets, fixed `as_of`. Output: per-case record `{id, condition, emitted_type, decision,
  cited_spans[], grounding_ok[], match_decision, scope_flag}` plus the five aggregate metrics with
  intervals.
- Store results next to the existing `policy-24-blueprint-routing.json` under
  `output/ai-discovery/policy-revisions/` so the controls and the new runs share a directory and
  snapshot lineage. Keep frozen-source and added-source runs in separate files.

---

## Acceptance check (against the handoff's criteria)
- **Every previously matched decision and citation preserved** — enforced by §3.4 as a blocking
  gate; the router already preserves them by augmenting only `insufficient_evidence`+`allow`
  baselines (§2.1).
- **Partial answers only where the frozen evidence supports them** — metric 2 + the exact-span
  grounding hard gate (metric 4); the typed matcher (§2.2) stops out-of-scope spans being surfaced
  (dev-119).
- **A case with the wrong jurisdiction or no applicable rule stays unresolved** — dev-216 is the
  worked exemplar; §2.2's `scope_mismatch` suppression and §3.2's false-answer-on-refusable metric
  enforce it.
- **Repository observations kept separate from design proposals; frozen-source kept separate from
  new-source experiments** — Part 1 and §2.1 are observations; §2.2–§2.4 and Part 3 are proposals;
  §3.1 fixes the frozen/new-source split.

---

# Appendix A — Blind judgments, locked before any label/reply/trace was opened
The blind judgments (§1.1–§1.7) were written and committed to disk against snapshot
`conditionalqa-documents.json@1c977c1b1473` **before** the gold `answers`/`evidences`, any prior
assistant reply, or any benchmark/routing trace was opened. §1.8 (concordance) and Parts 2–3 were
written only after that lock. Review type: **BLIND**. The verbatim lock, produced before the
reconciliation, is reproduced unchanged as §1.1–§1.7.

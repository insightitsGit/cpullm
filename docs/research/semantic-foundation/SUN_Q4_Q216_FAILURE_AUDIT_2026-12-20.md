# SUN failure isolation: dev-4 and dev-216

Status: audit of successful CI [50537266027](https://github.com/insightitsGit/cpullm/actions/runs/50537266027),
code 058d280b8db0c3a59dfabc84aedd132470c28f0b,
artifact 17330250161, native job 155936867715. Corpus blobs verified:
ConditionalQA dev.json 18897c1134859a6deb23a7368da26d21d6e8d96e and
documents.json 200464ae6568ee6bf6ce3324485be07d6d678b8a.
Evidence counts refer to archived annotations, not proof completeness or
current legal advice. No benchmark label enters retrieval, interpretation or proof.

## Validated checkpoint

- 140 automated tests passed, one skipped; all native jobs successful.
- 24/24 normal response contracts unchanged; independent provider ready 24/24,
  but 0/24 compiled raw goals, 0 verified raw decisions.
- Ingestion: 1964/1964 registered amplitudes match dense cores, 11130 word
  coactivations, 2173 sentence tags. Ledger reads 24/24 cases (1026 calls).
- Six archived misses: dense 10/22, after initial resonance 13/22, after graph
  hydration 16/22, final 17/22. Previous final 17/22; earlier evidence recovery,
  not improved answer accuracy.
- Authored two-goal control: two complete explicit leaf questions compiled;
  one verified, one remained unresolved. No compound promotion.

## Common execution blockers (ordered)

1. Both real API responses had protected `needs_clarification` with the
   request-format instruction despite the explicit Context/Questions input.
   The post-engine gate reports `protected_or_complete_status`. The independent
   provider diagnostic below is not the normal API answer. Do not relax the
   protected gate as part of this compiler investigation; separately trace
   the authenticated planner/clarification route.
2. `logical_compiler.compile_atom` rejects the original question;
   `logical_binding.bind_compiled` stops if goal is absent OR a scenario
   clause remains blocked. The new language plan produces advisory actions,
   not executable modal/conditional semantics.
3. Initial stored source graphs contain zero admitted rule candidates for each
   case. Source parsing is a separate failure, even if request parsing improves.
4. Hop proof replay records `not_invoked: uncompiled_goal`; additional chunks
   cannot rescue an absent goal. Later-hop source rules were not replayed,
   so zero initial candidates is not a statement about every final row.

## dev-4 — inherited property sale

Archived label: no. Both annotated paragraphs were in the dense seed and
their exact text SHA-256 matched the artifact.

- sun-policy-09-p0031 (61709448...): sale of home, tax on profitable sale
  of non-main home. Six candidate frames; zero rules; two rejected sentences:
  one `head:scope_or_coordination_marker`, one `head:subject:unresolved_reference`.
- sun-policy-09-p0032 (cae49a29...): main-home nomination and notification
  condition when inheritance produces two homes. Eight frames; zero rules;
  two `head:subject:unresolved_reference` rejections.
- Additional p0033 (retrieved) describes the consequence of not notifying
  the authority. Main-home status, timing, nomination, and sale outcome remain
  context-sensitive; do not infer them from the archived label.

Request trace: language plan correctly separates the tax-payment query from
the hypothetical sale-and-relocation clause, and identifies pay, sell, move,
inherit. Original compiler rejects `if` as `scope_or_coordination_marker`.
Even the isolated "Will I pay capital gains tax?" leaf is uncompiled; future
modal semantics must be represented before selecting a policy obligation.
Four scenario sentences blocked (possessive/dependent noun phrase x1, scope x3).
Initial 27 source graphs, 31 rejected source clauses (scope 11, boundary 10,
subject reference 9, root type 1), zero rule candidates.

Target structure: query of future/obligation modality for tax on sale of
identified property, with explicit hypothetical sale, intended relocation,
time and main-home qualification; no assertion that the sale occurred.
Bind generic policy subject 'you' only to a validated role variable and
possessive 'your home' to that variable, not an arbitrary entity. Handle
negated payment, explicit WHEN/IF, conditional and exception scopes
consistently at ingest and independent replay.

## dev-216 — UK to South Africa gift

Archived label: no. Annotated chunk sun-policy-15-p0002
(17c729c4...) was recovered by initial resonance, verified by exact hash.
It discusses goods posted/couriered to the reader from another country,
not a blanket exemption for sending a gift from UK to South Africa.
Seven frames; zero rule candidates; one `head:scope_or_coordination_marker`
rejection. The retrieved p0008 introduces a list of import destinations;
p0009/p0010 (Great Britain/Northern Ireland as destinations) are *not*
in the final retrieved union. Section/list completion is required to establish
the policy direction. Current corpus does not establish South African import
obligations; absence of an applicable rule must not become a negative answer.

Request trace: goal `unresolved_modal_or_aspect` (auxiliary "will");
candidate `uncovered_dependency_roles` (xcomp verb, infinitive marker,
compound noun, object, preposition, determiner). Existing frames identify
"need" with the first-person subject and subordinate "pay" with object duty
and "for the gift"; no executable future necessity composite. Scenario:
possessive/appositive name rejection x1, "would" intent/modal rejection x1.
Initial 21 source graphs, 22 rejected source clauses (boundary 14, scope 5,
subject reference 3), zero rule candidates. Proof replay skipped.

Also observed in qualified-relation candidates (not admitted): p0019
"You will not have to pay ..." is represented with subject "You will not",
modality "have to", polarity positive. p0008 "may have to" is labeled permission
with obligation text in its object. These are scope/negation errors, not
valid relations to execute. The appropriate representation distinguishes
NOT(obligation(pay)) from obligation(NOT(pay)), and possibility(obligation)
from permission. Preserve shipment direction, sender/recipient, origin,
destination and activity intention; match the source domain/direction before
proof. A non-applicable policy is not proof of no obligation.

## Next implementation order

1. Add compositional modal/action/negation IR with exact token spans, using
   existing dictionary, dependency frames, semantic graph and qualified
   relations: will + pay, will + need to + pay, may + have to, not + have to.
   Distinguish forecast, necessity, permission and uncertainty; do not guess
   jurisdiction or assume policy obligation solely from future tense.
2. Bind explicit first-person possessives, generic policy actor variables,
   event complements and direction; keep intentions separate from events.
3. Add source conditional/temporal and section/list scope compilation using
   original exact chunks, including bounded sibling heading/list hydration.
   Preserve source scope and model current/replay rules identically; use
   existing proof checker, never loosen the incomplete-source gate.
4. Add independent controls with different entities and domains: IF/WHEN
   hypothetical not asserted, negative obligation vs prohibition, nested
   modal, explicit participant/direction mismatch, incomplete list scope,
   unresolved referent; no test-only phrase or answer-label rules.
5. Rerun title/word-ledger and 24 benchmark in unchanged shadow mode. Report
   compiled goals, assumptions and source rule candidates independently from
   evidence coverage and verified decisions. Only then assess API admission
   separately with existing safety gates.

No production code changes in this audit. Preserve the verified checkpoint.

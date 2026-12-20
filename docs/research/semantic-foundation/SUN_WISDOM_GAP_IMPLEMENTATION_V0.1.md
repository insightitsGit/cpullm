# SUN + PrismWisdom: gap closure and acceptance specification v0.1

2026-12-20. Governing companions: SUN_END_TO_END_EXECUTION_V0.4.md and
PRISM_WISDOM_DESIGN_V0.1.md. Original CPU-LLM is authoritative; new research
capabilities separately flag-gated, shadow-only, no new fact store,
no caller/tenant scope expansion, no unbounded retrieval or auto-promotion.

## Current baseline and measurable target

Latest completed native/regression run 50598105972 at f6feebc: original
24/24 response contracts preserved; standalone, KB-wide lexical and explicit
conditional controls passed; 232 extra chunks; 18/22 final evidence items
for six historical misses; 0/24 independent raw goals compiled, no verified
raw hop. Preserve contract parity (not accuracy), report independent goals,
blocked assumptions, source clauses, proof coverage and unseen-question accuracy
separately. Do not tune against benchmark labels or relax production eligibility.

## Eight work packages

| Work | Contract and example | Acceptance and dependencies |
| --- | --- | --- |
| 1. Contextual compilation | Exact A role references, unique antecedent and scope; e.g. "The applicant is registered. Is that applicant eligible?" Literal class/role plus explicit request-local witness, not vector identity. A remains unverified. C compiler independently replays raw span and mapping. | Unique success; multiple/absent or competing reference rejected; no guessed he/it, possessive, event reference or source identity. Later expand clause/discourse, quantifier and time operators with controls. |
| 2. Source-side compilation | Symmetric logical grammar while ingesting B. "The applicant is eligible if the applicant is registered, unless the applicant is suspended." Keep antecedent and explicit negative exception prerequisite, exact source span and independent replay. | Explicit absence of exception necessary; unknown exception stays conditional, positive exception cannot yield negative eligibility by itself; reversed/ambiguous scopes, tampered/stale receipts rejected. Existing KB requires re-ingestion if newly compilable. |
| 3. Evidence strength | Source quality, domain, lineage, revisions, copied paragraphs and independence; repeated evidence is not additional independent support. | Duplicate/copy controls, conflict review; no numerical probability/strong support from similarity, count or voting. Reuse compound EvidenceRef, ClaimLedger and evidential node only with defensible masses. |
| 4. Conditional intelligence | Minimal Wisdom assessment from independently checked C conditional branches; classify missing explicit source premises, state limitations, avoid unsupported glass factors. | Exact proof lineage and approved source terms; condition not asserted, unknown vs contradiction preserved; no definite conclusion without proof. Later source-stated possibility and actionable research. |
| 5. Context and contradiction | Bind scope, units, time, jurisdiction, polarity and applicability before comparing rules; conditional contradictions are not unconditional contradictions. | Same-scope opposing rules quarantine; different conditions remain separate. No absence-as-negation or majority vote. Existing nonmonotonic/deductive check. |
| 6. Response realization | Preserve semantic atom, conditions, polarity and modality; final content terms from B/verified C, A only as labeled user referents/assumptions, reviewed mappings and grammatical glue only. | Every factual clause independently replays; mutation tests dropping if/may/not, swapping roles, invented values, thresholds or qualifiers rejected. Reuse realizer/derivation_check, not lexical overlap alone. |
| 7. Objective-based wisdom | A distinct user objective/constraints; compare supported options, don't infer weights, value preference or utility from word frequency. | Explicit criteria and assumptions; no recommendation as fact or automatic action; ambiguous objective requests clarification or conditional tradeoffs. Existing specialist gates unchanged. |
| 8. Bounded investigation | Shared scope/snapshot/deadline and remaining search/row/node budgets across SUN and D. Re-evaluate only on changed inputs; stop verified/conflict/no progress/budget. | Deterministic repeat, no recursion/app.ask, no fresh budget per layer, cancellation/ACL/version failure isolated. Missing premises guide same guarded PrismResonance/VectorPrism/lexicon hops. |

## First implementation increment

- CPU_LLM_CONTEXTUAL_REFERENCE=1 (also SUN + logical compiler enabled):
  only a demonstrative subject "this/that [exact noun]" matching a single
  definite topic in the complete user scenario. Restrict topic clauses to
  supported positive/negative state/type atoms with one explicit definite
  subject; exclude competing entities, blocked clauses, unresolved references
  and scope markers. Admit only if replacing demonstrative with definite
  article compiles exact goal on same subject, all other text unchanged.
  Keep exact question and antecedent spans, canonical surface, atom and
  diagnostic as request-local binding; independently replay at verifier.
  No general pronoun/possessive support or knowledge-based guessed identity.
- CPU_LLM_COMBINED_RULES=1 (ingest and verify with logical compiler enabled):
  strict ground single trailing IF + explicit comma UNLESS, at most three
  asserted-form antecedent atoms and one positive exception clause. No nested
  conditions, generic variables, uncertain/mixed modality antecedents or
  ambiguous punctuation. Use existing five-field atoms, add explicit negated
  exception to premises and preserve positive exception in exceptions. Existing
  deductive/nonmonotonic independent closure and exact source replay remain
  authoritative. Flag-off compiler unchanged; re-ingest relevant existing KB
  before using expanded rule receipts.
- Test exact original span, subject identity, competing/missing reference,
  flags, source hash replay, explicit exception false/true/unknown, wrong
  direction and nested scope. Native probe uses separate authored controls;
  keep paired 24 benchmark and legacy controls. No score claim until CI.
- Wisdom D execution, full rendering verification, evidence independence,
  context expansion and objective evaluation remain next increments. First
  Wisdom implementation should consume only verified C proof/conditional
  receipts and explicitly classify unknowns, no free-form answer generator.

## Release gates

Run existing native PostgreSQL/parser controls and paired original preservation,
independent benchmark raw-goal/assumption/source-rule counts, proof correctness
on unseen examples, exact source hashes/ACL/deletion/replacement/tamper,
deterministic repeats and flag-off latency/answer parity. Enabled p50/p95
and storage growth on larger corpora before promotion. Source/goal rejection
reasons and node/proof receipts logged without uncontrolled text retention.
All new functionality remains shadow and explicitly opt-in. Do not claim a
general solution from these narrow grammar controls.

## Second implementation increment

Proof-backed Group D is implemented as an opt-in shadow receipt and standalone
SUN-delegating method; see the controlled implementation section of
PRISM_WISDOM_DESIGN_V0.1.md. This implements the bounded core of work 4 and
part of 6, 8 (proof-aware surface and research-task selection only), plus
limited conflict handling and descriptive dedup in 3/5. It does not complete
source independence, shared execution/cancellation budgets, full claim ledger
integration, automated re-investigation or work 7. The raw-language compiler
gap remains a separate release blocker; preserve the paired legacy baseline.

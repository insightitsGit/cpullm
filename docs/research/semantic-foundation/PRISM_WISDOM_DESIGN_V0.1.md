# PrismWisdom: evidence-grounded conditional intelligence v0.1

Design decision, 2026-12-20. Companion to SUN_END_TO_END_EXECUTION_V0.4.md
(v0.5 amendment) and SUN_INTELLIGENCE_LAYER_V0.2.md. This is a specification,
not an implemented capability or a new answer engine. Name provisional.

## 1. Purpose and entry/exit

Deterministic reasoning alone is not enough when source evidence identifies a
real mechanism but decisive initial conditions are unknown. PrismWisdom shall
produce the strongest defensible conclusion, explicitly identify the conditions
and missing information, explore alternative consequences, and decide whether
more scoped retrieval or a clarification is useful. It must not manufacture a
fact to make an otherwise incomplete response sound intelligent.

SUN remains responsible for interpreting language, matching A to B, compiling
goals and invoking existing reasoning. Wisdom is an additive optional specialist
above that process. Integrated entry: existing eligible SUN shadow execution
after the original engine finalizes, with a compatible receipt and a shared
remaining budget. Explicit entry (proposed): app.prism_wisdom(message,
caller=trusted_context), reusing SUN's trusted standalone path and scope
validator, not app.ask or a second answer route. No new public endpoint.
Explicit subroutine may consume a validated same-request SUN receipt internally;
never trust arbitrary caller-injected proof, scope, scores, or evidence.
Original answers, protected routes, strict mode, historical gates and defaults
remain unchanged. End: validated request-local Group D receipt; only separately
reviewed promotion may deliver a user-facing answer. No index write, external
tool call, automatic knowledge promotion, action execution, or global learning.

## 2. Data and authority (A/B/C/D)

- A: original question, verbatim prompt values, local entities, declared
  objectives, assumptions and unresolved references. A is not independent
  evidence that a purported event or user assumption actually occurred.
- B: the sole factual source authority: current authorized retrieved chunks
  and exact source spans, typed source assertions/rules, conditions, polarity,
  modality, versions, units and namespace. A reviewed foundation rule may
  participate only after explicit scoped admission with rule ID, reviewed
  version, provenance, validity domain and applicability conditions; draft
  foundation laws, dictionary hints and PrismResonance hits are search
  candidates, not B proof premises. Retrieved sources can themselves disagree
  or be inaccurate; source-backed is not automatically universal truth.
- C: derived candidate relationships and independently replayed conclusions,
  distinguished by existing proof/epistemic types. Every verified C has a
  DAG of premise IDs rooted in B and any explicitly labeled A hypotheticals.
  An advisory C may nominate searches but never enter the proof premise set.
- D: request-local assessments, conditional outcomes, alternatives, missing
  variables, uncertainty, conflicting evidence, and research/clarification
  tasks. D is not a new factual knowledge base.

**Mandatory response invariant:** All factual content must be supported by B
through exact source spans or an independently replayed C derivation ultimately
rooted in B. Domain content words and concepts must be licensed by B, by
explicit A referents (not source facts), or by versioned reviewed lexical
mappings with witnesses. Standard grammatical glue, inflection and approved
unit/number formatting are allowed; a computed value requires an independent
calculation receipt with grounded operands and unit/domain checks. A content
word list or co-occurrence is NEVER sufficient to assert a new relationship.
Do not import latent model world knowledge, benchmark labels, an imagined
constraint, unlicensed synonym, or guessed definition into the response.
Unverified A assumptions and unverified C/D hypotheses must be marked as such;
never present them as B facts. Explicit requests for research questions may
include hypotheses tied to admitted source terms/mechanisms, not unsupported
assertions. If B has no support for a proposed factor, omit the factual claim
and seek more evidence or ask a neutral question.

## 3. Outcome contract: certainty is not one scalar

Reuse compound.schemas.EpistemicStatus and existing condition-binding proof
receipts; add an orthogonal Wisdom outcome classification in the optional
receipt, not a change to legacy answer_status or fact-publishability. Preserve
operator direction, modality, conditions, exceptions and source scope.

| Wisdom outcome | Required support | Allowed interpretation |
| --- | --- | --- |
| verified | existing checked proof or verified computation | scoped conclusion under stated assumptions |
| verified_conditional | replayable implication, explicit sufficient antecedents and exact sources | if conditions hold, consequent follows; not a claim conditions hold |
| strongly_supported | applicable source-stated support and explicit nonduplicate corroboration, scope and conflict review; reviewed qualitative admission policy | supported assessment with limitations, not proof or a percentage |
| mechanism_possible | source-stated possibility or checked conditional mechanism with relevant preconditions explicitly unresolved and no known disqualifier | it can occur under these conditions; not likely or guaranteed |
| conflicting | aligned same-scope incompatible assertions/branches | explain disagreement; never majority-vote away a conflict |
| unknown | absent/non-applicable evidence, unresolved reference or unsupported grammar | no meaningful conclusion established; say what would help |
| incomplete | budget, unavailable source, stale snapshot or missing coverage | distinguish system limitation from evidence of impossibility |

A verified conditional implication does not show the antecedent is realizable
or probable: check any known contradiction/applicability and state hypothetical
status. Missing evidence is not evidence of no, and a failure to prove a negative
is not evidence of yes. Possible is not likely. Lower certainty must not become
a loophole for unsupported factual claims. Strongly supported requires a
reviewed domain-sensitive sufficiency policy; until implemented, no automatic
strongly_supported label from scores, hit counts or consensus between nodes.
Do not claim independent evidence merely because the same statement occurs in
several overlapping chunks, copied documents or multiple retrieval passes.
Separate conditional/factual, epistemic and utility judgments.

## 4. Example: glass on a floor

Illustrative corpus only (not claims that these exact laws are already present
or approved in production). Assume B explicitly contains:
- a supported relation between drop height and impact velocity (under its
  stated falling conditions);
- impact can produce mechanical stress;
- a rule that brittle material can fracture above a defined fracture threshold;
- glass in the question is a brittle material, with a valid entity/type binding.

A asks whether the glass will break. C can expose a conditional path with the
threshold unresolved. D may report: "The glass can fracture if the impact
produces stress exceeding its fracture threshold; the available evidence does
not establish whether that threshold is exceeded." We can mention height as
a factor only if B connects it under applicable conditions. Thickness, floor
hardness, impact angle or glass composition cannot be added as relevant facts
unless a new authorized B source establishes the relationship. Do not equate
"hit" with "permanent deformation" or "weak" with a numeric threshold. Do not
invent alternative outcomes (e.g. shattering vs cracking) unless the respective
source mechanisms support them; "no definite outcome established" is a valid
state. Question selection: if the retrieved applicable rule identifies height
as unresolved and it is not recoverable from B, ask what height the glass fell
from. If no threshold relation can be compiled, expose only the supported
source statements and missing logic, not a fake verified conditional.

## 5. Execution and uncertainty-driven exploration

1. Receive validated A/B/C plus request identity, authorized scope, snapshot
   digest/model/foundation/dictionary version, original spans, deadline and
   shared remaining retrieval/node/row budgets. Reject missing or mismatched
   receipt configuration. Do not reparse a protected request into eligibility.
2. Enumerate applicable candidate outcomes from existing source rules and
   verified C, preserving qualifiers/negation; inventory prerequisites from
   rules, source-supported alternatives and known disqualifiers. A missing
   value must be an explicit unbound role, unresolved reference or named
   premise, not an invented factor. Distinguish unsupported language from
   missing evidence, ambiguity, conflict, unavailable data and resource stop.
3. Reuse compound.executor task envelopes and ReasoningContext / reasoning
   registry. Existing deductive/nonmonotonic checkers replay logical proof;
   causal/analogical/abductive nodes propose grounded mechanism candidates
   and alternative tests. Modal requires justified possible worlds,
   counterfactual a valid intervention model, temporal explicit intervals/
   ordering, spatial actual regions, fuzzy defined membership functions,
   probabilistic calibrated probabilities, possibilistic a justified possibility
   distribution, evidential justified independent masses and hypothesis
   frame. Never turn similarity embeddings into mathematical certainty
   (existing embed modes are diagnostic). Defer typed nodes with missing inputs.
4. Identify missing premises that could distinguish outcomes or resolve a
   conflict. Deterministic priority: applicability/explicit opposition,
   proof-critical missing premises, highly discriminating source-supported
   questions, then alternatives. Deduplicate by normalized goal + scope +
   unresolved role + snapshot. Request more B via existing guarded hop path:
   VectorPrism, PrismResonance, relation-first lexical fallback, graph hydration
   and exact hash/scope. Use original shared remaining two-round/four-search,
   forty-row and node-call budget; no fresh budget per layer. Existing
   cooperative ten-second hop limit is not a hard full request timeout.
   Each changed B union revalidates C and D; no repeated unchanged parse or
   cyclic candidate-as-evidence. Source-dependent bindings require independent
   recompile/replay. No speculative law promotion or external web search by D.
5. If B cannot resolve a decisive known variable, ask one focused user
   clarification when helpful. Do not imply the unknown value is true. Stop
   on checked conclusion, unresolved conflict, no discriminating target,
   unchanged inputs, budget/cancellation or configuration failure; emit
   explicit stop_reason, remaining missing conditions and evidence coverage.
   Avoid endless research merely because uncertainty exists.
6. Render only an admitted conclusion/conditional and necessary limitations.
   Reuse existing deterministic realizer/derivation checker; proposed
   role-specific constructions must preserve scope, negation, modality and
   conditions. Every factual clause and content term maps to exact B evidence
   or checked C lineage; grammar scaffolding is separately licensed. Independently
   replay the rendering and logical proof, then audit final claims. The existing
   compound.claims lexical proxy alone is insufficient for new multi-source
   causal/conditional assertions. Fail closed to source-backed excerpt/
   clarification/unknown on a failed or incomplete audit. Default shadow output
   never substitutes for the production response.

## 6. Decision wisdom beyond physical mechanisms

For decision questions, objectives and constraints are A data, not facts of the
world. Distinguish "what can happen?" from "what should I do?". D may compare
source-supported effects of mutually exclusive or compatible alternatives
across time horizons. Record explicit decision criteria, authority and user
preferences; never infer or impose weights, utilities, social values, or
optimality from frequency. Missing preference -> present tradeoffs or clarify,
not a definitive recommendation. Conflicting goals should be exposed. A
recommendation is a conditional assessment under declared criteria, not a
verified factual conclusion or an authorization to act. Existing protected
medical/legal/financial/strict/other specialized routes retain ownership.

## 7. Proposed structured receipt

```yaml
schema: prism-wisdom-v1
mode: shadow
promotion: blocked
index_write: false
request_id: same_trusted_request
group_b_snapshot: pinned_digest
outcomes:
  - classification: verified_conditional
    claim_ref: checked_C_id
    source_refs: [exact_B_evidence_id]
    conditions: [hypothetical_antecedent_id]
    assumptions: [labeled_A_id]
    unresolved_roles: [explicit_missing_role_id]
    counterevidence: []
    render_constraint: preserve_conditional_scope
research_tasks:
  - kind: missing_premise
    premise_ref: explicit_missing_role_id
    authority: retrieval_only
stop_reason: evidence_or_budget_state
```

All IDs above illustrative. Include node input/output/version receipt refs,
evidence hashes and offsets, source/condition coverage, conflict flags, model
or law identity where applicable, actual budget deltas and rendering audit.
No invented confidence number. Future result consumer must check tenant,
request, scope, current hashes, original goal and provenance DAG. Use existing
compound EvidenceRef/Claim/EpistemicStatus/ClaimLedger contracts instead of
a second epistemic governor; review integration with existing claim
governance/meta-orchestration, Discovery/Synthesis and PrismThinker before
introducing new adapters. No new cross-request memory.

## 8. Gap assessment and implementation order

Current CI run 50598105972 at f6feebc: native/regression passed, 24/24 normal
response contracts unchanged (not accuracy), standalone and scoped lexical
control passed, conditional control passed. Independent raw goals 0/24;
232 additional chunks vs 210 previously; six historical misses 18/22 evidence
items final, unchanged. All 24 normal production routes protected/compound,
not ordinary SUN invocation. First blockers: references 3, generic object 1,
scope/coordination 3, modal/aspect 5, compositional modal action 4, uncovered
roles 1, object noun dependents 3, subject noun dependents 3, multi-sentence 1.
No verified independent hop. Wisdom design is not a fix for these failures.

P0:
- Expand SUN contextual reference/variable binding and symmetric source/rule
  compiler, using independently annotated goals/conditions and actual failed
  traces. Distinguish unsupported syntax from recoverable missing bindings;
  allow re-execution when B actually changes. Do not relax normal route gates.
- Implement minimal D receipt using only already validated B source statements
  and C conditional proofs, exact lineage and explicit unknowns. No new proof
  type or production promotion. Include independent controlled glass-like
  examples and missing threshold/negation/contradiction variants.
- Define and test proof-aware deterministic conditional surface constructions
  and claim-level audit: licensed vocabulary AND relation, no missing modality
  or fabricated condition; existing lexical proxy alone is insufficient.
- Define uncertainty/stop criteria and source scope completeness; negative
  claims need explicit opposition or a sound closed-world contract (not
  absence in retrieved subset). Validate applicability and counterevidence.

P1:
- Connect existing typed node registry to D via reviewed adapters; define
  epistemic transitions and conditional checkers for each enabled output.
- Add source quality/provenance independence, recency/domain/jurisdiction,
  dedup/mirror handling and conflicting rule review. Establish qualitative
  support criteria before any "strongly supported"/"likely" statement.
- Shared execution budgets across SUN and D, context/version pinning, cancellation,
  deterministic priority, resource accounting and runtime failure isolation.
- Grounded clarification/research selection, decision criteria and explicit
  tradeoff contracts; no autonomous action or arbitrary utility assignment.

Release tests: flag-off parity and enabled p50/p95/CPU/storage; paired 24-case
preservation plus independent accuracy (do not mix with archived 18/24);
unseen domain/word senses; goals with definite/conditional/possible/unknown/
conflicting/incomplete outcomes; false antecedents and impossible conditions;
same words reversed roles, unsupported modifier/number, copied source,
multi-chunk causal chain with insufficient proof, stale/foreign/tampered
evidence, source deletion, contradictory qualifications, prompt injection,
budget/cancel/repeat and renderer dropping "if/may/not". Require zero
unsupported factual clauses in controlled outputs, independent precision/
recall for admitted conclusions and missing-condition identification, and
source/budget telemetry. Do not promote until independently reviewed.

## Gap-closure implementation plan

See [SUN_WISDOM_GAP_IMPLEMENTATION_V0.1.md](SUN_WISDOM_GAP_IMPLEMENTATION_V0.1.md) for all eight work packages and initial controlled contextual-reference/source-exception increments.

## Controlled implementation: proof-backed Group D v1

Flag `CPU_LLM_PRISM_WISDOM=1` (default off) adds a nested
`prism_wisdom` receipt after the existing SUN candidate boundary. An explicit
`Appliance.prism_wisdom(message, caller=...)` delegates once to standalone SUN,
using its guard, trusted CallerContext, same parser, foundation release and
retrieved Group B; it never retries app.ask. No changes to ingestion, vector
marking, PrismResonance, dynamic reasoning routing, normal answer or admission.
The existing C verifier and reasoning registry are reused; D adds no node calls.

D independently replays the raw A query and scenario, exact B proof quotes
and hashes, compiled premises, exception polarity and ordered steps; it checks
a single source namespace and rejects assumption-only conclusions. A is never
promoted to B, and the proof is limited to the retrieved subset. Receipts carry
the request, foundation release, snapshot hash, original evidence IDs,
lineage, conditions, scenario assumptions and explicit stop reason. Invalid
or unsupported proofs fail closed and do not erase the SUN receipt.

Status: verified (under supplied scenario where applicable), verified_conditional,
unknown, conflicting, incomplete, disabled. Conditions are sufficient, not
asserted or necessary. Research tasks name proof-critical unresolved premises
with exact B rule evidence; an explicit user-query hypothetical is not itself
a research task. Tasks are advisory/retrieval-only, not executed or stored.
No probability or support score: distinct excerpt counts are descriptive only,
not independence. No free-form response from unproved premises.

Fixed conditional constructions render asserted ground state/type/relation
atoms only, checked against the existing atom parser; conditions, polarity
and user-scenario qualification cannot be dropped. Modal/event/other
unsupported surfaces remain structured-only. This is a separate shadow
renderer, not an integration into the production realizer or final answer.

Caps: 40 scoped rows, 32 proof steps, 4 branches, 8 research tasks, 24
entities; a cooperative one-second replay check, not a hard runtime deadline.
No additional searches or reasoning-node calls. Existing SUN still controls
retrieval; D does not reopen the corpus or re-read a changed source snapshot.
Full cross-layer deadline, cancellation, objective optimization, source
independence/quality, broader contextual contradiction, iterative guarded
research and generalized language compilation remain outstanding. Native
paired and standalone exception controls plus focused tamper/render tests
are release checks; no production promotion and no benchmark accuracy claim.

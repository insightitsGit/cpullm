# Original-engine-first SUN extension contract (proposal v0.1)

## Verified architecture

The historical 18/24 is the archived reviewed-policy first-turn score, not
automatic raw-language accuracy. The historical path uses original scoped
snapshot retrieval, reviewed predicates/facts/unknowns, exact source-span
binding, PrismThinker PolicyEvaluator, and staged recovery. The historical
six misses (dev-4/28/119/33/216/86) are all insufficient decisions; three
have partial verified claims. Original reviewed inputs and database
manifest remain missing. Do not infer or construct them from expected
labels, old answers or candidate score.

CI 48 standalone grouped corpus (17 documents, 187 exact chunks) achieved
100% mean annotated evidence recall on 23 measurable cases, modal extension
off/on, 1/24 compiled goals, 0 verified candidates. Native initial/shadow
contracts unchanged 24/24; 254 regression tests passed. The context-handoff
experiment reduced visible evidence recall to 13.04% compared with 100%
legacy scenario recall. Leave that experiment disabled.

Code inspection:
- semantic_understanding_node.legacy_scenario_enabled() explicitly returns
  false when CPU_LLM_SEMANTIC_NODE is enabled, even if legacy scenario
  evidence is enabled. Existing post-engine attachment protects verified
  answers, clarification, compounds, strict/time-scoped requests and other
  protected paths. Do not flip these gates as a quick fix.
- Historical replay-policy-conceptual-frontier.py uses judge(), original
  evaluate_reviewed_policies.evaluate(), scoped snapshot and staged
  recovery. Its reviewed adapter is not equivalent to Appliance.ask().
- semantic_contract.py already carries validated candidate-only Group A/B
  frames, exact spans/hash, release, search targets, promotion blocked and
  index_write false; reasoning_context.py and staged_policy_recovery.py
  already provide reasoning and scoped retrieval mechanisms.

## Target topology

1. Original engine runs unchanged: guard/authentication -> existing
   retrieval (including existing PrismResonance and relational stores) ->
   existing reasoning and staged recovery -> verified response.
2. The authoritative original response stays immutable. On a genuinely
   unresolved, eligible claim, the host may separately produce a bounded
   shadow repair request. Partial verified claims are protected; only the
   unresolved claim is eligible after explicit contract validation.
3. SUN receives the exact original request, role/assumption observations,
   scoped original retrieved evidence, reviewed rule/condition references
   and explicit unresolved obligations. It must reuse that evidence before
   requesting more, use existing retrieval/hops rather than a replacement
   index, and preserve provenance. The original engine is never bypassed.
4. SUN emits advisory candidate structures and missing information, not
   authoritative facts, new approval, or a decision override. Original
   source replay and existing authorized evaluator/verifier independently
   assess candidates. Unapproved/ambiguous rules remain proposals; a user
   scenario is a hypothesis unless independently validated.
5. Keep candidate proof and original public response separate in shadow
   mode. Any later promotion requires separate explicit approval, no
   original correct answer loss, proven same authority/snapshot, conflict
   checks and no protected-path changes.

## Proposed typed handoff (version 1, not implemented)

EngineToSUN: request digest + exact original question/scenario, tenant and
host-validated caller, authorized source scope and immutable snapshot/as_of,
foundation/compiler releases; baseline status, reply/proof digest,
verified claim references, failure/unknown identifiers; bounded retrieved
rows with document IDs, original chunk bytes/digest, offsets, and ordering;
authorized existing rule IDs/versions/provenance. No benchmark labels, raw
expected decisions, credentials or mutable baseline references.

SUNToEngine: request/snapshot/contract digests; typed candidate Group A
assumptions, entity/action/role/modal/condition bindings, source-backed
Group B references with exact spans, unresolved conditions, bounded
retrieval targets and optional candidate proof. Candidate-only,
index_write=false, promotion=blocked. Require source scope, exact bytes,
snapshot and approval validation on every replay; no authority can be
granted by the candidate; reject stale or conflicting bindings.

EngineVerification: reference to the immutable original receipt, replay
status, verified candidate and exact evidence references or typed failure,
remaining unknowns. Existing verifier/evaluator only. Do not overwrite
baseline response, merge assumptions into B, or automatically persist
candidate rules. Deterministic limits on hops, predicates, rows and time.

## Verification sequence

A. Restore original reviewed inputs and snapshot; verify provenance and
   run original 24 unchanged with SUN off. Require all original 18 matches,
   not just aggregate score. If absent, report blocked; the 18/24 record
   is an audit reference only. Controlled reviewed fixtures are independent
   development tests and not substitutes for original inputs.
B. Implement adapter at the existing post-recovery reviewed boundary only
   behind a research flag, with synthetic independent controls. Separate
   legacy route flag from SUN overlay flag in controlled test design;
   existing runtime clarification/strict/access/as_of/specialist guards
   remain untouched. Explicit trusted benchmark driver may carry and enforce
   historical snapshot identity; no unscoped runtime fallback.
C. Run paired original and original-plus-SUN same inputs/snapshot, all
   24 cases; compare full original immutable contracts, baseline correctness,
   receipts/coverage, verified candidates on unresolved cases, latency.
   Candidate status is not a final answer. The six misses are evaluation
   cases only, not runtime routing or rule generation keys.
D. Adversarial controls: existing verified answer receives no repair;
   partial verified claim preserved, unresolved obligation only; swapped
   source/scope/tenant, stale snapshot/hash, ambiguous modal, unapproved rule,
   conflict, timeout, and candidate mutation all fail closed. Require no
   original correctness regression, no source writes or response mutation,
   same flag-off performance and deterministic reruns; only then consider
   separate promotion design approval.

Status: proposed contract, existing wiring audited. No runtime changes,
no claimed accuracy improvement; missing original fixtures block live
18-case acceptance. Next review should focus on exact source and obligation
handoff before compiling new natural-language rule families.

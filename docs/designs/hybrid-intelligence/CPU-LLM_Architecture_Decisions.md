# CPU-LLM Compound Intelligence: Architecture Decisions

Status: living record. Each decision names its context, the decision and its consequences.
Decisions marked **Owner review** change or interpret an agreed requirement and need the project owner's confirmation.

## ADR-001: One outer coordinator, opt-in, above the existing routes

**Context.** Design 01 proposes a Meta-Reasoning Orchestrator; `docs/reversal-research-design.md` proposes a
Reversal Research coordinator (not implemented). Design 03 describes Discovery Synthesis as "a specialized
coordinator beneath the meta-orchestrator". The handoff forbids competing orchestration frameworks.

**Decision.** `cpu_llm.compound.orchestrator` is the only outer coordinator. It is reached only through the new
opt-in `ask(..., orchestration=...)` parameter (Python and HTTP). Discovery Synthesis, the Adaptive Bridge and the
domain assistants are *engines* registered in the Capability Registry, not separate coordinators. Reversal Research,
if built later, must register as an engine too. The default `ask` path is unchanged.

**Consequences.** Existing callers see no change. Every new capability is planned, budgeted and traced the same
way. Reversal Research remains a design.

## ADR-002: Adapters call internal executors, never public `ask`

**Decision.** Engines in `compound/engines/cpu_nodes.py` call `_ask_single`, `strict_evidence.answer`,
`execute_math`, `execute_inference`, `execute_frontier`, `execute_deepen`, `execute_invention`,
`execute_cross_domain`, `execute_document` and `finance.validate_message`. Each existing executor keeps its own guard
checks, strict refusals and publication rules; the adapter converts the response into a typed `NodeReceipt`.

**Consequences.** No recursion. A single-task orchestrated request returns byte-identical reply text and statuses
to the legacy route (verified by `tests/test_compound_live.py`). `_ask_single` still updates the appliance's
conversational turn state, exactly as a legacy ordinary question would.

## ADR-003: Database-backed engines run serially; parallelism is for pure engines and provider calls

**Context.** The existing appliance does not document thread safety for concurrent `_ask_single` calls on one
instance (it has a separate `ask_concurrent` seat mechanism).

**Decision.** Manifests declare `concurrency_safe`. Only pure engines (finance checks, external provider calls,
discovery packaging) run in the bounded thread pool. Database-backed CPU nodes run sequentially in stable order.

**Consequences.** Correctness over speed. Parallel speedups apply to external investigation and pure checks only.
A synchronous node call cannot be pre-empted; a deadline is enforced between calls and on parallel waits.

## ADR-004: Explicit status mapping; unknown statuses are rejected

**Decision.** `schemas.LEGACY_STATUS_MAP` maps every existing `answer_status` to an `EpistemicStatus` (or to "no
claim"). Unknown values raise `UnknownStatus` and become a failed receipt. Only `supported`, `computed_verified`,
`computed_approximate` and `derived` are publishable as facts; a `supported` claim must carry evidence.

## ADR-005: Strict evidence wins everywhere

**Decision.** Under strict evidence the planner maps factual, comparison, arithmetic and document intents to the
`strict_lookup` task type (served only by `core.strict_evidence`) and turns every other intent into a refusal gap.
Manifests cannot be both external or generative and strict-compatible (enforced at construction). `hybrid` and
`interpret` are ignored under strict mode, so no provider is contacted.

## ADR-006: Contradictions are detected conservatively and never voted away

**Decision.** The ledger compares two publishable claims only when a conservative parse gives the same subject
(Jaccard >= 0.8 over content words) and predicate, and either polarity differs for the same object or quantities
in the same unit differ. Unparseable claims are not compared (no guessing). Conflicts are quarantined, both sides
are shown and the status becomes `conflicting`.

**Consequences.** High precision, limited recall: paraphrased or unit-converted conflicts are not detected yet.
This is recorded as a known limitation.

## ADR-007: Follow-ups only for a specific, resolvable gap

**Decision.** Two deterministic follow-ups exist: (1) one deeper authorized retrieval when the ordinary answer is
`insufficient_evidence`/`unsupported`; it replaces the original only if it produces source support; (2) in
`research` mode, Deepen for the top `deepen_top` Frontier candidates using the full candidate objects. Every task has
a fingerprint; repeated identical work is rejected. Rounds, node calls and wall time are budgeted.

## ADR-008: Specialist command split inside orchestration only

**Decision.** The existing request planner splits only at recognized question starts. Inside orchestration,
`intent.decompose` additionally splits at explicit command prefixes (`Frontier:`, `Deepen:`, `Math:`, `Compute:`,
`CrossDomain:`, `Constraint Check:`, `Nammade:`, `Research:`) preceded by sentence punctuation. Source offsets are
preserved. The legacy planner is unchanged.

## ADR-009: Combining a specialist flag with orchestration is an error

**Decision.** The existing one-specialist-per-call rule stays. `orchestration` together with `frontier`, `deepen`,
`invent`, `nammade`, `cycle_search`, `inference`, `compute`, payment fields or agent flags raises `ValueError` before
retrieval. Multi-specialist work is expressed in the prompt and decomposed by the orchestrator.

## ADR-010: External providers extend, not replace, `ExternalLLMFallback`

**Decision.** `ExternalLLMFallback` and its `external_unverified` contract are unchanged. The new provider registry
is separate and tenant-scoped; an application's existing `generate(prompt, token)` callable can be registered as a
provider through `CallableProvider`. *(Owner review: Design 06 says "extending the existing ExternalLLMFallback";
extending by composition was chosen to avoid changing its public contract.)*

## ADR-011: API keys first; OAuth/OIDC is an extension point that fails closed

**Decision.** The credential broker supports API keys and local endpoints without credentials. The credential type
enum includes `oauth_access_token` and `workload_identity`, but no flow is implemented; configuring one raises
`UnsupportedCredential`. This follows the handoff ("prioritize API-key authentication").

## ADR-012: Encrypted local vault with a separately protected key; no plaintext fallback

**Decision.** Local appliances store credentials in an AES-256-GCM vault (`cryptography`, already a transitive
dependency and now declared explicitly). The key comes from `CPU_LLM_VAULT_KEY` or a key file that must not be
group- or world-readable. Without a key the broker refuses to store secrets. Hosted deployments should implement the
`SecretStore` protocol over a managed secret manager. The registry stores opaque references only.

## ADR-013: Healthcare assistant is a contract plus a disabled-by-default adapter

**Context.** The Hello Doctor implementation is not in this repository. A private `insightitsGit/HelloDoctor`
repository exists, but attaching it to this session was refused by the session's permission policy.

**Decision.** Implement the versioned `clinical-adapter-v1` contract, the assistant's safety envelope (red-flag
escalation, missing-information detection, physician review, PHI isolation, audience policies) and a
`HelloDoctorAdapter` that loads the engine from a configured module path at runtime. Ship a clearly fictional
reference graph for tests only. The capability is unvalidated, disabled by default and refused in production.
**Owner review / blocker:** grant access to the Hello Doctor repository (or vendor its package) so the adapter can be
bound to the real interface and validated with clinicians.

## ADR-014: Urgent red flags notify; they never wait for approval

**Decision.** Following Design 07 ("do not delay urgent care for routine approval"), a red flag produces an
immediate `escalated`, `urgent` review item and a prominent notice in the same response. The approval gate applies
only to consequential actions, which the initial release does not perform.

## ADR-015: Novelty is always scoped

**Decision.** Discovery outputs report `novelty_scope` as `inspected_corpus` (explicit-claim absence in the
authorized snapshot) and `run_history`. Worldwide novelty is never claimed; external literature review remains the
existing opt-in `literature_reviewer` hook.

## ADR-016: Discovery Synthesis is a registry engine behind an explicit prompt prefix

**Context.** Design 03 describes a coordinator "beneath" orchestration. Under ADR-001 there is only one outer
coordinator.

**Decision.** Synthesis is the `discovery.synthesis` engine (task `discovery_synthesis`, feature
`discovery_synthesis`). It is planned only when the prompt starts with `Synthesize:` or `Discovery synthesis:`
inside orchestration; no new public flag was added. It reads the run's frozen snapshot, is seeded by Frontier and
Invention outputs, and runs the Design 04 investigation only when the hybrid gateway is available. All output is
`UNVERIFIED_HYPOTHESIS` with promotion blocked. **Owner review:** confirm the prefix rather than a public flag.

## ADR-017: The bridge runs as a follow-up, not as a retry loop

**Decision.** In research mode, a Frontier `shortage` or `insufficient_evidence` schedules one `discovery.bridge`
task through the existing follow-up policy (ADR-007). The bridge diagnoses first. It repairs only within the corpus
vocabulary, never retries access denials, and turns missing coverage into a source request. An external planner is
optional; its proposals are validated against drift, injection and vocabulary.

## ADR-018: Domain assistants are read-only registry engines; actions become approvals

**Decision.** `domain.finance` and `domain.healthcare` are ordinary registry engines with risk tier
`review_required`. A requested financial action creates a payload-bound `finance.action` approval. No write adapter
exists, so approval executes nothing in this release. Finance uses integer minor units (floats in input are
refused) and needs an explicitly sourced FX rate. Healthcare follows ADR-013 and ADR-014.

## ADR-019: Deep-retrieval follow-up cost is accepted for now

**Context.** The live benchmark shows about +60 ms when the first `core.answer` is insufficient. In the measured
cases, the follow-up did not change the answer.

**Decision.** Keep the single bounded follow-up (ADR-007) and document the cost. A predictor that skips the
follow-up when a deeper search cannot change the outcome is follow-up work. **Owner review:** acceptable latency
budget for adaptive mode.

# CPU-LLM: Adaptive Meta-Reasoning Orchestrator

**Design and implementation specification | v0.1 | December 2, 2026 | Proposed**

## 1. Objective and baseline

Enable CPU-LLM to reason over the outputs of multiple specialized nodes within a single request, rather than treating one specialist's response as the final answer. Preserve CPU-first execution, explicit evidence, tenant isolation, deterministic decisions and abstention. Improve response completeness and language quality without increasing unsupported claims.

The current repository documents an ordinary ChorusGraph pipeline and separate specialist routes; the public API generally accepts one explicit specialist per call. Some routes already compose services (Frontier/Deepen, CrossDomain/Constraint Check, abductive bridge). Reuse these rather than duplicating their reasoning. Derive milestones 1–4 are documented as implemented; public ask integration remains pending. The proposed Reversal Research coordinator is not implemented. This specification is a design, not an assertion that the code has been audited or tested.

## 2. Architecture and ownership

Request → Guard and authorization → Intent and task decomposition → Meta-planner → Bounded execution graph → Claim/evidence ledger → Meta-reasoning and verification → Canonical semantic response → Language realization → Final verification → Reply.

Use an outer coordinator above the existing graph and specialist dispatch, with a registry of typed internal adapters. Reuse ChorusGraph where suitable. Each execution round is a DAG; a bounded outer loop can schedule additional rounds. Do not recursively call public ask or allow individual specialists to publish directly in coordinated mode. Exactly one final response owner. Existing standalone routes remain unchanged.

The coordinator reasons over explicit claims, dependencies, scope and proof receipts, not merely concatenated text. It can decompose questions, select applicable nodes, identify missing premises, compare competing conclusions, and request additional work. It cannot invent evidence or bypass a specialist's publication restrictions. Every registered node should be consumable through an adapter where meaningful; do not run every node for every request.

## 3. Node registry and routing

Each adapter declares ID/version, input/output schemas, capabilities, prerequisites, accepted epistemic statuses, policy constraints, cost estimates, concurrency safety, and deterministic ordering key. Return structured receipts even when unsupported, blocked, incomplete or failed.

- Core graph: guard, retrieve, resonate, dense, relational, disentangled, hyperbolic, identity, causal, catalog, detail, spans, think, cognize, grammar, shine, model01, reply. Reuse existing internal boundaries; suppress intermediate publication.
- Retrieval/analysis: deep, compare, brief, frame, research/investigate. Expand only for identified evidence gaps; reuse authorized snapshots and retrieval caches.
- Hypothesis: Frontier proposes up to 50 candidates; Deepen assesses selected full candidate objects; invention, Nammade, abductive bridge and CrossDomain provide alternative mechanisms. Preserve unverified labels and promotion blocks.
- Verification: rule inference, constraint check, Math, Derive, cycle search, strict evidence. Check compatible units, domains, assumptions and scope. Derive requires an internal adapter and integration tests before activation.
- Presentation: document, stylistic/style_verify, PrismLexicon, grammar, shine and existing rendering. Creative gather/imagine stays segregated from factual claims; discover remains optional. Finance and payment paths retain their existing policy gates; orchestration cannot authorize transactions.

## 4. Proposed API and execution contract

Add opt-in `orchestration` to Python and HTTP after schema review. Example: `app.ask(question, orchestration={"mode":"adaptive", "max_rounds":3, "max_node_calls":12, "max_seconds":30, "max_parallel":2}, target_level="A2")`. These are proposed defaults, not currently supported parameters. Modes: legacy (default initially), adaptive, research (explicit higher budget). Existing explicit specialist requests keep legacy semantics unless a documented compatible coordinated mode is selected. Reject conflicting flags before retrieval. Strict evidence policy wins and retains its existing bypass; do not route strict requests into speculative or learned generation.

RequestContext: request ID, canonical tenant, caller permissions, source scope, snapshot/version, policy version, question, task IDs, presentation preferences, limits. Immutable or defensively copied.

Task: ID, goal, dependencies, required evidence, permitted capabilities, priority, state. NodeReceipt: node/version, task ID, input references, claims, evidence IDs, proof, status, completeness, cost, error, execution trace. Claim: stable ID, subject/predicate/object, polarity, quantifier, conditions, units, time, scope, epistemic status, evidence/proof IDs, dependency IDs. Reuse existing epistemic types; map node-specific statuses explicitly and reject unknown values. Response: canonical claims, answer text, citations, uncertainty, alternatives, gaps, execution status, routing receipts and optional verified renderings.

## 5. Deterministic meta-reasoning algorithm

1. Guard and freeze authorized snapshot; normalize intent and decompose into atomic tasks with explicit dependencies. Ask for clarification if essential inputs are missing.
2. Select eligible nodes using capability match, missing evidence, expected cost and fixed policy priorities. Tie-break by stable node/task IDs. No learned router in v0.1.
3. Execute ready tasks; parallelize only independent, concurrency-safe adapters. Merge receipts in stable order, not completion order. Cache by tenant, authorization scope, snapshot, node/version, normalized input and policy.
4. Normalize claims and build a dependency graph. Deduplicate identical claims without double-counting shared evidence. Distinguish direct quotations, checked calculations, derived conclusions, hypotheses and unknowns.
5. Evaluate coverage, contradictions and proof obligations. Compare only aligned units, populations, time, definitions and assumptions. Track opposing evidence separately. A conflict is not resolved by majority vote or confidence averaging.
6. Schedule targeted follow-up tasks when a specific gap can be resolved: deeper retrieval, independent calculation, inference replay, alternative representation, or Deepen. Reject repeated identical work; use visited task/input fingerprints. Stop on completion, no progress, cancellation or exhausted budget.
7. Construct one canonical answer from accepted claims. Preserve disputed or incomplete items as such. Verify claim dependencies, source scope and citations; abstain on unsupported required conclusions. Render and verify wording independently before publishing.

A source-supported claim is not necessarily true in the world. A checked hypothesis remains a hypothesis. No automatic promotion to factual knowledge or writes to the index. Confidence scores, if exposed, describe evidence support or execution quality, not calibrated truth probabilities unless independently calibrated.

## 6. Language quality and user choice

Always produce a readable default rendering of the canonical semantic answer, using existing verified construction paths where supported. Offer explicit simple English, advanced English, technical or formal style; reuse target_level and style controls where compatible. Preserve canonical text and claim ledger separately so presentation changes need not rerun reasoning if authorization and snapshot remain valid.

Use discourse planning to order conclusions, explanations, caveats and citations; resolve references and avoid repetition. Realization must preserve entities, numbers, units, negation, modality, quantifiers, causal direction and conditions. Verify each output clause against its claim IDs and check required claim coverage. Reject unsafe synonym substitutions or unsupported connective words. Fall back to canonical wording or source quotations if verification fails. Existing style coverage is limited; expand construction families incrementally with inverse-verification tests. Strict mode keeps its literal-evidence restrictions.

## 7. Worked execution examples

Research: “Could mechanism X reduce GPU memory use without reducing throughput?” Retrieve baseline evidence → Frontier → group candidates by mechanism → Deepen selected candidates (e.g., top three, configurable) → CrossDomain if needed → Constraint Check for compatible numerical bounds → compare alternatives → report supported facts, unverified leads and falsification plans separately. No claim of novelty without independent review; no experimental result without actual measurements.

Math: “Why does this identity hold, and what is its value at x=0?” Split into proof and evaluation → Derive and Math where supported → verify domain and proof steps → reconcile → produce one answer with derivation and numeric result. If Derive is unavailable or incomplete, report the verified calculation separately.

Ordinary fact: retrieve → existing reasoning and validation → reply. Do not invoke Frontier or invention merely to increase response length. Missing evidence triggers targeted deep retrieval or abstention, not speculation.

## 8. Reliability, security and performance

Enforce guard and tenant scope before any adapter call, cache read or snapshot access. Never let generated claims grant permissions. Treat retrieved text as data, not executable instructions. Keep receipts tenant-scoped; redact sensitive source content in operational logs. No external model or literature adapter unless separately authorized; CPU-only default. Read-only orchestration; existing mutation and payment confirmations remain mandatory.

Proposed limits: 3 rounds, 12 node calls, 30 seconds, 2 concurrent adapters; research limits explicitly configured by operator. Bound candidate counts, memory, tokens/words and per-node deadlines. Use cancellation and worker cleanup; distinguish timeout from unsupported. Fixed work budgets and stable merge ordering support replay; wall-clock cutoff may produce machine-dependent partial results. Record snapshot, versions, plan, limits and stop reason. Do not promise byte-identical results across timing-dependent runs.

## 9. Implementation milestones and acceptance

M0: inventory actual registry and dispatch code; freeze legacy baseline and test corpus. Identify shared snapshot interfaces, thread safety, status mappings and Derive integration. Reconcile with proposed Reversal Research; do not create competing coordinators.

M1: typed contracts, adapter registry, immutable context, deterministic planner and trace-only shadow mode. No publication changes. Test policy precedence and tenant isolation.

M2: opt-in multi-node execution for evidence/retrieval and Math/Derive where available. Add bounded repair loop, claim ledger, conflict quarantine, one response owner. Test missing inputs, contradictory units, timeout, cancellation, duplicate evidence and cycles.

M3: integrate Frontier/Deepen, research, invention, CrossDomain and Constraint Check. Preserve full candidate objects and unverified statuses. Add remaining adapters by capability and policy; unsupported adapters explicitly reported.

M4: canonical semantic response and verified default/optional language rendering. Test negation, numerical values, conditions, quantifiers, citations, coverage and fallback. Reuse existing stylistic and lexical contracts.

M5: benchmark and staged rollout. Compare legacy vs adaptive on frozen factual, compound, research, math, adversarial and cross-tenant cases. Report claim precision, required-claim coverage, citation entailment, contradiction handling, abstention accuracy, human-rated readability, p50/p95 latency, CPU and peak memory. Proposed release gates: zero observed unsupported published claims in frozen safety suite; zero cross-tenant leaks; all strict-mode and legacy regression tests pass; identical plans on fixed inputs/work budgets; measurable compound-answer coverage improvement without precision regression. Set latency/readability thresholds after baseline measurement. Zero observed errors is not a universal guarantee. Keep feature flag and rollback to legacy.

## 10. Decisions and repository references

Approved direction: deterministic meta-reasoning, coordinated multi-node responses, verified language generation and user-selectable presentation. Proposed by this design: outer coordinator, opt-in rollout, schema names, initial budgets and milestones. Exact adapter boundaries, package location and performance targets require code review. No code changes or benchmark runs were performed.

Repository references (main branch documentation reviewed December 2, 2026):
- https://github.com/insightitsGit/cpullm/blob/main/docs/node-graph-research-playbook.md
- https://github.com/insightitsGit/cpullm/blob/main/docs/prompt-flag-map.md
- https://github.com/insightitsGit/cpullm/blob/main/src/cpu_llm/pipeline.py
- https://github.com/insightitsGit/cpullm/blob/main/docs/stylistic-generation-spec.md
- https://github.com/insightitsGit/cpullm/blob/main/docs/strict-evidence-spec.md
- https://github.com/insightitsGit/cpullm/blob/main/docs/derive-node-design.md
- https://github.com/insightitsGit/cpullm/blob/main/docs/reversal-research-design.md
- https://github.com/insightitsGit/cpullm/blob/main/docs/frontier-deepen-v2-spec.md
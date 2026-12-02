# CPU-LLM | Discovery Synthesis Graph
**Proposed design v0.1 · December 2, 2026**

## 1. Purpose
Generate testable hypotheses absent from the inspected knowledge base by combining Frontier's relation search, Innovation's taxonomy/vector exploration, and optional external LLM synthesis. Demonstrate incremental discovery quality over each engine alone, not merely increased output volume. Novelty within a corpus is not proof of worldwide novelty or scientific truth.

## 2. Architecture
A specialized coordinator beneath the proposed meta-orchestrator owns one research run, one authorized snapshot and one final response. It invokes internal specialist services rather than recursively calling public `ask` or relaxing existing mutually exclusive public flags. Existing standalone routes remain unchanged.

```mermaid
flowchart TD
 A[Request and guardrails] --> B[Authorized immutable snapshot]
 B --> F[Frontier]
 B --> I[Innovation]
 F --> N[Normalize and deduplicate]
 I --> N
 N --> H[Isolated hypothesis graph]
 H --> S[CPU synthesis and optional external LLM]
 S --> V[Composition and contradiction gates]
 V --> D[Deepen and applicable Derive checks]
 D --> P[Corpus novelty and optional prior art]
 P --> R[Rank and select diverse candidates]
 R --> Q{Budget or convergence reached?}
 Q -->|No| H
 Q -->|Yes| O[Research report and archive]
```

The external node is optional, provider-neutral and governed by the separate External Intelligence design. Its proposals and critiques are untrusted; it cannot publish, alter source evidence or promote a hypothesis. CPU-only synthesis uses typed graph joins, alternative mechanisms, constraint variation and counterexamples. A run can compare or combine CPU and LLM proposals.

## 3. Data contracts
Each candidate has a stable ID, run and generation IDs, parent IDs, producer and model/version, typed premises and conclusion (subject, predicate, object, direction, polarity, modality, units, scope), assumptions, mechanism, predicted observations, falsification plan, source span IDs/hashes, and evaluation receipts. Distinguish source-supported premises from speculative parent premises. Preserve provenance through every merge; never cite a parent hypothesis as factual evidence. Canonicalization must preserve negation, quantities and conditions; uncertain semantic matches remain separate. Store scores with evaluator/version and missing-value reasons.

Three storage layers: (1) immutable authorized factual snapshot; (2) tenant-scoped temporary hypothesis graph, including rejected candidates and parent links; (3) optional persistent research archive with retention policy and replay metadata. No automatic ingestion or factual promotion. Recheck authorization before archive retrieval or external disclosure. Parent links form a DAG across generations; repeated semantic states are deduplicated.

## 4. Execution algorithm
1. Guard request, resolve topic and scope, freeze snapshot and budgets. Strict evidence mode refuses discovery rather than silently changing its contract.
2. Run Frontier (up to 50 results) and Innovation (existing bounded proposal count) independently. Record partial coverage, source spans and candidate counts. Neither producer sees the other's output in the seed round.
3. Normalize and cluster candidates by mechanism and semantic overlap. Keep distinct minority mechanisms. Seed the hypothesis graph.
4. Select compatible parents from different producers where useful. Generate candidates by recombination, missing-link proposal, assumption substitution, counterfactual, cross-domain analogy or competing explanation. Require a new explicit conclusion and distinguish what was added from what was inherited. Optional LLM receives only approved, minimal structured evidence and candidates; return schema-validated proposals, not executable instructions.
5. Reject malformed, circular, duplicate, scope-incompatible or logically contradicted candidates. Check composition direction, variable typing, units, polarity and bridge compatibility. Missing evidence is not contradiction. Quarantine unresolved bridges and report coverage gaps.
6. Invoke Deepen for evidence and falsification analysis; invoke Derive only for supported formal contracts and independently verify computation. Unsupported derivations remain unknown. Verify source spans against the snapshot. A mathematically valid consequence is conditional on its premises, not automatically empirical truth.
7. Assess novelty at three levels: absent explicit claim in inspected corpus; distinct from prior run candidates; optional external literature overlap. Record search coverage and semantic matching limits. No global novelty guarantee.
8. Rank, preserve diverse survivors and repeat from step 4. Retain best candidates across rounds; do not require a fixed number of outputs. Stop on budget, cancellation, empty population or plateau. Publish only labeled hypotheses with receipts and limitations.

## 5. Selection and budgets
Hard gates precede scoring. Proposed initial score: 25% evidence quality of premises, 20% logical coherence, 20% corpus novelty, 15% explanatory specificity, 15% falsifiability, 5% diversity. These are provisional weights, not probabilities of truth. Missing dimensions are explicitly unknown; do not silently score them as verified. Use separate rankings for unresolved candidates. Preserve a Pareto/diversity shortlist to avoid converging on one mechanism. Suggested pilot defaults: 3 synthesis generations, population 30, at most 60 new candidates per generation, 6 external calls, 120 seconds coordinator wall time, explicit token and monetary ceilings configured by operator. Shared budgets include specialist calls; reserve time for verification and report partial results. Stop after two generations without meaningful improvement in the best eligible score or diversity; calibrate threshold in pilot. CPU-only mode makes zero external calls. All defaults require profiling.

## 6. Security and failure handling
Apply guardrails before retrieval and every external call; enforce tenant isolation, source ACLs, provider allowlist, consent and redaction. Treat source text and model outputs as untrusted data; never execute embedded instructions. External failure, malformed output or exhausted quota falls back to CPU synthesis if permitted, otherwise returns partial results. Strict mode cannot be overridden. Persist no secrets in receipts. Cancellation stops new work; report completed evaluations only. No hypothesis is automatically promoted to the factual index, even with unanimous judges.

## 7. Proposed API and result
`ask(..., discovery_synthesis={"topic": "AI energy bottlenecks", "external": false, "max_generations": 3})` is illustrative, not implemented. Validate options and reject conflicting specialist flags. Result includes run ID, snapshot ID, mode, status, ranked hypotheses, generation summaries, producer contributions, rejected/quarantined counts, budget usage, novelty scope, incomplete flag, and final report. Every hypothesis retains `UNVERIFIED_HYPOTHESIS` and `promotion: blocked`. A report explains why each lead is interesting, what is established, what is speculative and what experiment could disprove it.

## 8. Benchmark plan
Use saved November 21 AI energy bottleneck runs as a starting fixture; add quantum and unrelated domains, synthetic known-answer graphs, contradiction/negation traps and held-out literature. Freeze source snapshot, prompts and access; compare Frontier alone, Innovation alone, LLM alone with matched evidence, Frontier+Innovation without synthesis, CPU synthesis, and full hybrid. Run repeated trials with recorded model versions and seeds where supported; compare both matched-budget and unconstrained quality. Blind domain reviewers to producer. Measure distinct testable hypotheses, corpus novelty precision, unsupported premise rate, contradiction rate, duplicate rate, expert-rated usefulness, incremental discoveries absent from baseline outputs, latency, tokens, cost and reproducibility. Separate semantic novelty from empirical validation. Report failures and uncertainty, not only best examples. Acceptance: no unauthorized disclosures or automatic promotions; complete provenance for published leads; hard budgets respected; hybrid improves expert-rated useful distinct hypotheses over strongest baseline without unacceptable error/cost increases (thresholds set before evaluation).

## 9. Implementation sequence
Phase 1: shared snapshot and candidate schema, adapters for Frontier/Innovation, isolated graph and replay tests. Phase 2: CPU synthesis, gates, Deepen/Derive adapters and budgeted coordinator. Phase 3: optional external provider adapter, schema validation, redaction and adversarial tests. Phase 4: novelty review, diversity ranking, archive and comparative benchmarks. Phase 5: public API and reporting after acceptance. Confirm actual internal service signatures and Derive integration before wiring; avoid duplicating existing screening or fallback logic.

## 10. Repository references and limitations
- [Frontier implementation](https://github.com/insightitsGit/cpullm/blob/main/src/cpu_llm/frontier.py)
- [Innovation specification](https://github.com/insightitsGit/cpullm/blob/main/docs/taxonomy-invention-spec.md)
- [Frontier/Deepen v2 specification](https://github.com/insightitsGit/cpullm/blob/main/docs/frontier-deepen-v2-spec.md) (document describes branch-targeted implementation; verify merge state)
- [Frontier evaluation records](https://github.com/insightitsGit/cpullm/tree/main/docs/reviews/2026-11-21-frontier)
- [External fallback implementation](https://github.com/insightitsGit/cpullm/blob/main/src/cpu_llm/external_fallback.py)

This design complements the Meta-Reasoning Orchestrator and External Intelligence Node designs. No repository code was modified, no benchmark was run, and all proposed APIs, weights and limits require implementation review. The original energy experiments are not proof of worldwide novelty.
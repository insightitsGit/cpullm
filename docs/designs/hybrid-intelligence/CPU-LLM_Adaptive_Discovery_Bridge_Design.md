# CPU-LLM Adaptive Discovery Bridge Node
Design 05 | v0.1 | 2026-12-02 | Proposed

## Purpose
Provide reverse feedback from an optional LLM to Frontier and Innovation when discovery stalls. The Discovery Seed Node owns forward evidence packaging; this bridge owns diagnostic-driven query repair and retry coordination under the Meta-Reasoning Orchestrator. Discovery Synthesis owns hypothesis evolution. Preserve the immutable user objective and never substitute an unrelated research question.

## Graph
```mermaid
flowchart TD
 U[Immutable user objective] --> F[Frontier or Innovation]
 F --> D{Useful candidates?}
 D -->|Yes| S[Discovery Seed Node]
 D -->|No or partial| X[Diagnostic classifier]
 X --> P{Repairable and authorized?}
 P -->|No| A[Report blocker or request evidence]
 P -->|Yes| L[Optional LLM query planner]
 L --> V[CPU policy and objective validation]
 V --> B{New query and budget?}
 B -->|Yes| F
 B -->|No| A
```

## Diagnostic contract
Proposed `DiscoveryDiagnostic`: run_id, objective_id, snapshot_id, node, attempted_query, normalized_query_hash, status, candidate_counts_by_stage, rejection_reasons, topic_coverage, missing_terms, contradiction_summary, budget_used, remaining_budget, allowed_scope, previous_attempt_ids. Classify from actual receipts, not model speculation. Distinguish ambiguity, lexical mismatch, missing coverage, incompatible relations, duplicate candidates, topic drift, exhausted budget, access denial, provider failure and no viable candidate. Add instrumentation where existing nodes lack reliable counters; unknown remains unknown.

## Reverse protocol
Send a trusted system prompt, immutable objective, diagnostic and only authorized minimal evidence. Ask the LLM for structured `QueryRepairProposal` records: query_id, parent_attempt_id, target_node, query_text, repair_strategy, rationale, expected_new_coverage, assumptions, required_sources. Strategies include synonym expansion, decomposition, abstraction shifts, mechanism-focused queries, relation reversal as a question (not an asserted fact), and cross-domain exploration within authorized scope. Missing evidence produces a source request rather than invented premises.

CPU validation checks schema, authorization, objective alignment, semantic drift, duplicate normalized queries, node compatibility, unsupported presuppositions and remaining budget. Treat new terminology as search terms, not facts. Reject prompt injection, scope expansion, unauthorized tools and unsafe instructions. Never retry access denial or strict-evidence requests via external generation. If objective alignment is uncertain, ask the user before material scope changes.

## Bounded controller
Use a shared run ledger and one snapshot; invoke internal specialist services rather than recursive public ask. Proposed defaults: 3 repair rounds, up to 3 queries per round, 2 concurrent specialist executions, shared 120-second wall deadline and explicit external token/cost ceilings. These are provisional and subordinate to operator policy. Preserve original candidates and partial results. Stop on cancellation, exhausted budget, repeated query, no measurable improvement over two rounds, adequate candidates, or nonrepairable failure. Measure progress using newly covered authorized relations, distinct viable hypotheses and reduced rejection rates, not number of words. Report actual termination reason.

## CPU-only and failure behavior
With LLM disabled, use deterministic synonym/taxonomy expansion and bounded decomposition where available, or return the diagnostic. Provider timeout, invalid output or denial must not erase existing results. Do not automatically ingest external suggestions or promote hypotheses. Keep query lineage and receipts scoped to tenant and snapshot; redact sensitive data before transmission and logging.

## Implementation and tests
1. Instrument Frontier/Innovation diagnostic adapters and common status schema.
2. Implement deterministic classifier and query validator with objective checks.
3. Integrate optional External Intelligence adapter and budgeted retry controller.
4. Connect successful candidates to Discovery Seed and Synthesis; add audit receipts and feature flags default off.
5. Test empty KB, ambiguous terminology, adequate KB with lexical mismatch, contradiction, budget exhaustion, repeated queries, drift, tenant isolation, injection, strict mode, provider failure, cancellation and CPU-only parity.

Benchmark original queries, deterministic repair and LLM-assisted repair with matched corpus and resource budgets. Measure recovery rate on repairable failures, false recovery on missing evidence, objective drift, valid novel hypotheses, cost and latency. Include AI energy bottleneck fixtures and held-out cases. Do not equate a recovered hypothesis with verified discovery.

## Repository references
- https://github.com/insightitsGit/cpullm/blob/main/src/cpu_llm/frontier.py
- https://github.com/insightitsGit/cpullm/blob/main/docs/frontier-deepen-v2-spec.md
- https://github.com/insightitsGit/cpullm/blob/main/docs/prompt-flag-map.md
- https://github.com/insightitsGit/cpullm/blob/main/docs/strict-evidence-spec.md
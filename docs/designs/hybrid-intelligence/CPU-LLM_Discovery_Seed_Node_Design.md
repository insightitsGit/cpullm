# CPU-LLM Discovery Seed Node
Design 04 | v0.1 | 2026-12-02 | Proposed

## Purpose and boundary
Convert each Frontier or Innovation hypothesis into an independently executable, evidence-rich research package for the optional External Intelligence Node. Discovery Synthesis owns evolution; the Seed Node owns packaging and lineage, not final judgment. Preserve CPU-only behavior when external access is disabled.

## Flow
```mermaid
flowchart TD
 F[Frontier] --> N[Normalize seed]
 I[Innovation] --> N
 N --> R[Scoped evidence retrieval]
 R --> P[Policy and context budget]
 P --> L[External Intelligence Node]
 L --> V[CPU verification]
 V --> S[Discovery Synthesis]
```

## Input and output contracts
Proposed `DiscoverySeedPackage` fields: schema_version, run_id, seed_id, parent_ids, origin_node, original_objective, snapshot_id, hypothesis, typed_relation_paths, premises, assumptions, source_support, relevance, novelty_scope, evidence_refs, counterevidence_refs, missing_information, falsification_plan, context_budget, policy_receipt. Evidence records carry document/chunk ID, exact span offsets, content hash, excerpt, relation direction and source classification. Scores retain originating semantics; unknown is not zero. Never invent missing provenance.

Three distinct message layers: trusted system instructions; structured seed; untrusted RAG evidence. The system instructions require alternative mechanisms, assumption challenges, predictions, tests, and explicit uncertainty. Source text cannot override instructions. External response schema: seed_id, candidate_id, parent_ids, proposed_claims, mechanism, assumptions, cited_evidence_ids, counterarguments, predictions, falsification_tests, missing_evidence. Reject malformed outputs and unknown evidence IDs; independently check actual entailment.

## Execution
1. Freeze authorized snapshot and objective; normalize each actual candidate without padding (Frontier cap 50; current Invention cap eight).
2. Retrieve exact premises first, then relevant context, counterevidence and definitions; preserve provenance and scope. Deduplicate and prioritize by evidence utility, not merely similarity.
3. Enforce external disclosure policy, tenant isolation, redaction and token limits before serialization. If essential evidence cannot be transmitted, abstain or use CPU-only path; never silently imply complete context.
4. Schedule one logical branch per seed with bounded concurrency; batch only when isolation and attribution survive. Reserve budget for verification. Proposed initial limits: 4 concurrent calls, 8k context tokens per seed, 20 calls per run; configurable under operator ceilings. Report deferred seeds.
5. Treat provider output as untrusted; validate schema, provenance, relevance, contradictions and applicable computation via CPU nodes. Return candidate receipts to Synthesis for optional cross-seed recombination. No automatic factual indexing or promotion.

## Failure and audit
Record snapshot, seed hash, prompt template version, model/version, policy decision, evidence IDs, truncation, latency, token use, cost, retries and verification outcomes. Avoid logging sensitive raw content by default. Provider errors preserve original hypotheses. Strict evidence mode bypasses the discovery workflow. Cancellation and deadlines propagate to all branches.

## Implementation plan
Add internal seed builder and schema, adapters for Frontier and Invention, scoped evidence packer, provider transport via External Intelligence, response validator and lineage receipts. Do not recursively invoke public ask or combine currently incompatible specialist flags; meta-orchestrator dispatches internal services. Integrate with Discovery Synthesis and Adaptive Discovery Bridge via typed contracts.

## Acceptance and benchmarks
Test exact citation preservation, directionality, missing evidence, prompt injection, cross-tenant denial, redaction, truncation, malformed output, provider failure, CPU-only parity, cancellation and reproducible seed IDs. Compare hypothesis-only prompting versus evidence-rich packages with matched model, corpus and token/cost budgets; measure blinded novelty within corpus, testability, unsupported claims, diversity, latency and cost. External literature review is separate from proof of global novelty. No implementation or performance claim is made.

## Repository references
- https://github.com/insightitsGit/cpullm/blob/main/src/cpu_llm/frontier.py
- https://github.com/insightitsGit/cpullm/blob/main/docs/taxonomy-invention-spec.md
- https://github.com/insightitsGit/cpullm/blob/main/src/cpu_llm/external_fallback.py
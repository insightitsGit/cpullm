# CPU-LLM External Intelligence Node
## Hybrid reasoning and bidirectional judgment — design and implementation specification
**Date:** 2026-12-02 | **Status:** Proposed, v0.1 | **Dependency:** CPU-LLM Meta-Reasoning Orchestrator specification

### 1. Objective and baseline
Combine optional external language-model capabilities with CPU-LLM's evidence retrieval, specialist reasoning, independent verification and controlled publication. The external model is a replaceable consultant, not a trusted authority. Preserve standalone operation and CPU-first execution. Improve measurable reliability, coverage and language quality relative to both standalone systems; superiority is a hypothesis to test, not an established result.

The current `ExternalLLMFallback` handles allowed unsupported single-turn requests, requires one credential source, and returns `external_unverified` with no accepted evidence. Reuse its provider integration concepts; do not silently change its legacy contract. The ordinary ChorusGraph and explicit specialist routes remain compatible. The proposed meta-orchestrator owns multi-node scheduling and final publication.

### 2. Operating modes
| Mode | Producer | Reviewer | Publication |
|---|---|---|---|
| standalone (default) | CPU-LLM | existing CPU checks | existing contract; no provider calls |
| llm_judge | CPU-LLM | external model critiques | CPU policy and evidence gate |
| cpu_judge | external model | CPU claim-level checks | supported claims only by default |
| mutual | both, alternating | each critiques the other | deterministic arbitration |
| collaborative | orchestrator-selected nodes | CPU checks plus optional external critique | deterministic arbitration |

Expose independently configurable external enablement, producer, reviewer and permitted capabilities. Modes are presets, not permission grants. External judging is advisory; agreement is not independent proof. Strict evidence mode bypasses external calls and preserves existing literal-evidence/exact-calculation rules. Disabled means no network, credential resolution or provider initialization on the request path.

### 3. Architecture and execution
```mermaid
flowchart TD
 A[Request] --> G[PrismGuard and authorization]
 G --> O[Meta-orchestrator and budget]
 O --> C[CPU reasoning and retrieval nodes]
 O --> E[External intelligence adapter]
 E --> V[Untrusted result validation]
 C --> S[Shared claim and evidence state]
 V --> S
 S --> J[Deterministic judgment and gap analysis]
 J -->|Bounded targeted follow-up| O
 J -->|Stop| P[Publication gate]
 P --> R[Verified semantic response and rendering]
```

The orchestrator selects tasks based on intent, missing evidence, contradiction, capability and budget. It may use retrieval, relational/causal channels, Thinker, Cognize, Math, Derive (when integrated), Frontier, Deepen, rule inference, constraint checks and output verification. Do not invoke all nodes blindly or recursively call public `ask`; use typed internal adapters respecting specialist preconditions and one response owner. Freeze the authorized source snapshot for a run; record any explicitly authorized snapshot refresh as a new verification epoch.

External capabilities: candidate generation, alternative hypotheses, critique, counterexamples, decomposition, gap identification, planning suggestions, and constrained surface realization. A provider cannot invoke tools, write knowledge, change authorization, or decide publication. Each proposal is a typed data record, not executable instruction.

### 4. Claim-level verification
Split external text into atomic claims with subject, predicate, object, polarity, modality, qualifiers, units, population, time, dependencies and original text offsets. Preserve compound dependencies and distinguish factual, computed, inferred, hypothetical and stylistic content. Reject or quarantine ambiguous extraction; never drop inconvenient clauses. Search authorized ingested documents for support AND counterevidence using existing retrieval and relation channels. Check actual entailment, not merely similarity; match entity, direction, conditions, units and scope. Validate citations against actual chunk IDs, versions and exact spans. Use independent arithmetic/proof tools when eligible.

Statuses: `supported`, `contradicted`, `partially_supported`, `insufficient_evidence`, `computed_verified`, `conflicting_evidence`, `unverified_hypothesis`, `invalid`. Partial support requires splitting into independently assessed clauses or withholding the compound claim. No evidence is not falsity. Source support is not proof of real-world truth. A derived claim requires replayable premises and a licensed inference; a hypothesis stays unverified even if plausible. External citations and provider confidence are leads only. Do not automatically ingest model output.

### 5. Bidirectional judgment and stopping
CPU-to-LLM: send minimal authorized claim/evidence packet and ask for missing assumptions, counterexamples, coverage and language defects. Require structured critique with target claim IDs, issue type and suggested check. CPU independently checks each critique. LLM-to-CPU: obtain candidate answer, extract claims, retrieve and check each claim, then return only unresolved issues for revision. Mutual mode alternates these operations. Maintain an append-only per-run claim ledger and dependency graph; invalidate dependent conclusions when a premise changes. Do not count repeated agreement as additional evidence. Detect repeated state hashes, non-improving rounds, contradictions and exhausted budgets. On disagreement prefer independently checked evidence; otherwise disclose uncertainty or abstain. Never let either judge override policy.

Proposed initial limits (configurable operator ceilings): two external calls, two revision rounds, 30 seconds total, 32 atomic claims, 8,000 outbound tokens and 2,000 inbound tokens; optional monetary cap enforced before dispatch. Limits are starting hypotheses, not measured optimal values. Use bounded concurrency and provider timeouts; cancel outstanding work on termination. On provider failure preserve valid CPU results or abstain, without implicit provider switching. Record stop reason and incomplete coverage.

### 6. Proposed contracts
`ExternalIntelligenceOptions`: enabled, mode, provider_id, model_id, allowed_capabilities, max_calls, max_rounds, deadline_ms, token_budget, cost_budget, disclosure_policy. Operator restrictions intersect caller settings; invalid combinations fail before retrieval. Provider adapters implement `generate_structured(request, deadline) -> ExternalResult`; capability negotiation includes structured output and local/remote classification. Credentials are server-owned references, never prompt fields. Validate response schemas, size, IDs and finite numbers; reject unknown executable fields.

`ClaimRecord`: claim_id, normalized proposition, original span, origin, dependencies, evidence_refs, verdict, check_receipt, unresolved_issues. `ExternalCallReceipt`: provider/model/version if available, purpose, request digest, redacted scope, token counts, cost if known, duration, status. `HybridReceipt`: mode, plan ID, snapshot ID, policy version, executed nodes, claim verdicts, rounds, stop reason, coverage, publication decision. Preserve existing response fields and add an optional `hybrid` sidecar. Proposed Python API: `app.ask(question, hybrid={"enabled": True, "mode": "cpu_judge"})` (JSON uses `true`). Names are provisional; align with actual flag registry and HTTP schemas during implementation.

### 7. Security and privacy
Apply PrismGuard and tenant authorization before retrieval and again at outbound disclosure and inbound publication. Remote disclosure is deny-by-default unless operator and caller permissions allow the provider and data category. Minimize/redact evidence, secrets and identifiers; support local-only providers and explicit no-document-sharing mode. Never share cross-tenant data. Treat retrieved documents and external outputs as untrusted against prompt injection. Do not execute provider-suggested commands or URLs. Use scoped credentials, encrypted transport, approved endpoint allowlists, retention policy and redacted logs. No external response may mutate corpus, policies or credentials. Test strict mode and disabled mode for zero external calls, including failure paths.

### 8. Output and user experience
Return one coherent answer with citations and calibrated uncertainty; optional claim-level audit and judge comparison. Preserve canonical semantic claims separately from wording. External paraphrases must pass independent semantic checks for polarity, numbers, units, conditions and coverage; otherwise retain canonical text. Honor simple/advanced English preferences using existing lexical/style capabilities where supported. Distinguish source-supported facts, checked computations and unverified research suggestions. Default factual publication excludes unsupported external claims; any explicitly permitted advisory appendix must be visibly labeled and never available under strict evidence. Explain partial answers and provider failures without exposing private data.

### 9. Implementation milestones
1. Audit existing fallback, graph registry, policy precedence and meta-orchestrator interfaces; freeze compatibility tests.
2. Introduce typed provider adapter and opt-in configuration, fake provider and security gates; preserve legacy fallback behavior.
3. Implement CPU-as-judge claim extraction, evidence binding and deterministic verdicts; test adversarial and compound claims.
4. Add LLM-as-judge structured critiques; validate critique targets and independent follow-up checks.
5. Integrate mutual and collaborative scheduling with shared state, bounded retries, budgets and cancellation.
6. Add verified rendering, receipts, user controls and operational telemetry; benchmark before enabling for production.

### 10. Benchmark and release gates
Freeze a corpus and held-out cases across factual QA, contradictions, missing evidence, math, multi-hop reasoning, hypotheses, language rewriting, prompt injection and tenant isolation. Compare CPU-only, same external model alone, external model with identical retrieval context, CPU-judge, LLM-judge and mutual/collaborative modes. Use identical task inputs, source permissions and disclosed budget settings. Measure factual precision, unsupported published claims, citation entailment, coverage/abstention, independent proof accuracy, fluency (blinded human review), latency p50/p95, CPU/memory, external tokens/cost and disclosure volume. Report confidence intervals and failure cases; repeat nondeterministic provider runs. Include ablations for critique, retrieval, verification and revision. Do not claim universal superiority from a narrow benchmark.

Hard release gates: no unauthorized disclosure or cross-tenant leakage in security tests; zero provider calls in disabled/strict mode; no unsupported claim labeled verified in frozen adversarial suite; no regression in existing standalone contracts; all published evidence references resolve and all computed proofs replay where supported; budget and failure tests pass. Quality improvement targets to be set after baseline measurement. Provider nondeterminism means full hybrid output is not necessarily reproducible; replay stored provider results to reproduce deterministic decisions.

### 11. Repository references and open decisions
- [Existing fallback implementation](https://github.com/insightitsGit/cpullm/blob/main/src/cpu_llm/external_fallback.py)
- [Node graph and research playbook](https://github.com/insightitsGit/cpullm/blob/main/docs/node-graph-research-playbook.md)
- [Strict evidence contract](https://github.com/insightitsGit/cpullm/blob/main/docs/strict-evidence-spec.md)
- [Prompt and flag map](https://github.com/insightitsGit/cpullm/blob/main/docs/prompt-flag-map.md)
- [Stylistic generation contract](https://github.com/insightitsGit/cpullm/blob/main/docs/stylistic-generation-spec.md)

Open decisions: provider selection, local model support, outbound consent UI, claim extraction implementation, cost ceilings, exact schema names, benchmark thresholds and rollout strategy. This design is not implemented or benchmarked; no repository changes are authorized by this document.
# CPU-LLM Compound Intelligence: Implementation Status

Branch: `claude/cpullm-master-implementation-xlk0se` (not merged to `main`; merging needs owner approval).
Related documents: [Roadmap](CPU-LLM_Master_Implementation_Roadmap.md) ·
[Architecture Decisions](CPU-LLM_Architecture_Decisions.md) · [Benchmark Report](CPU-LLM_Benchmark_Report.md) ·
[Security Validation Report](CPU-LLM_Security_Validation_Report.md) ·
[Claude Regression Report](CPU-LLM_Claude_Regression_Report.md).

## 1. Summary

| Phase | Design | Commit | State |
|---|---|---|---|
| 0 | Audit, baseline, roadmap | `f99a846` | Done |
| 1 | 06 Compound foundation | `9cb634b` | Done |
| 2 | 01 Meta-Intelligence Orchestrator | `59d874e` | Done |
| 3 | 02 External and multi-LLM intelligence | `451e520` | Done in code; **not exercised against real providers** |
| 4 | 04 Discovery Seed | `22fe5a7` | Done (external investigation tested with scripted providers only) |
| 5 | 03 Discovery Synthesis | `a733ea5` | Done |
| 6 | 05 Adaptive Discovery Bridge | `6d7546d` | Done |
| 7 | 07 Finance, Healthcare and human oversight | `20d5314`, `5a809d9` | Done; Healthcare uses the Hello Doctor AI Doctor Engine (prototype, synthetic data; clinician validation deferred by the owner) |
| - | Benchmarks, reports, README | `ff1702b` | Done; configurations 2-5 not run with API credentials |
| - | Orchestrator-controlled fallback and synthesis | `5a809d9` | Done (ADR-010, ADR-016) |
| - | Pre-merge regression with Claude as the LLM | this commit | Done; 9 defects found and fixed ([report](CPU-LLM_Claude_Regression_Report.md)) |

## 2. Feature maturity

| Feature | Maturity | Default |
|---|---|---|
| `ask(..., orchestration=...)` (adaptive / research) | Implemented | Feature on; per-request opt-in |
| Legacy `ask` behaviour | Unchanged | - |
| Capability registry, policy, budgets, audit, approvals | Implemented | Internal |
| `ask(..., hybrid=...)` external providers and judgment modes | **Experimental** | Feature off; deny-by-default disclosure |
| Credential vault and broker (API keys) | Implemented | Needs an operator key |
| OAuth/OIDC credentials | Roadmap | Fails closed |
| Input interpreter (external) | Experimental | Feature off |
| Discovery Synthesis (`Synthesize: <topic>`) | Implemented (outputs are unverified hypotheses) | Feature on; opt-in through orchestration |
| Discovery Seed external investigation | Experimental | Needs hybrid |
| Adaptive Discovery Bridge | Implemented (deterministic); external planner experimental | Feature on; research mode |
| Finance Assistant (read-only) | Implemented | Feature on; actions need approval and are never executed |
| Healthcare Assistant (Hello Doctor AI Doctor Engine) | **Prototype, clinically unvalidated** | Feature on when the engine is installed; refused in production; physician review required |
| Orchestrator-controlled external fallback | Experimental | Off; per-request `orchestration.fallback` |
| Orchestrator-scheduled synthesis | Implemented | `orchestration.synthesis=auto` |
| Derive adapter | Roadmap | Not registered |
| Comparative benchmark against real LLMs | Roadmap | Needs credentials |

## 3. Test results

Final regression on this branch with PostgreSQL + pgvector 0.8.0 and the cached encoder:
**see section 7** for the exact totals. Only the 3 pre-existing baseline failures remain (see the Roadmap,
section 1). They were present before this work and are unrelated to it.

New test modules: `test_compound_foundation.py`, `test_compound_orchestrator.py`, `test_compound_external.py`,
`test_compound_discovery.py`, `test_compound_assistants.py`, `test_compound_live.py` (live tests skip without a
database).

## 4. Backward compatibility

- `Appliance.ask` keeps its signature and behaviour. `orchestration` and `hybrid` are new keyword arguments that
  default to `None`; when both are `None`, the call takes the unchanged legacy path.
- HTTP: `orchestration` and `hybrid` were added to `_ASK_FIELDS` and `docs/openapi.json` with type validation. The
  OpenAPI parity test passes.
- The one-specialist-per-call rule still applies to the specialist flags. Combining a specialist flag with
  orchestration raises an error (ADR-009).
- Strict-evidence mode is unchanged and dominates every new path (ADR-005).

## 5. Known limitations

1. The lexical claim verifier does not label antonymous-verb contradictions as `contradicted`. They are still not
   published.
2. The deep-retrieval follow-up adds about 60 ms when the first answer is insufficient, even when it cannot change
   the outcome.
3. Synthesis operators work on relation chains. They do not extend Invention's entity-attribute prototypes.
4. The bridge does not repair double inflections ("bearings wearing").
5. Novelty is scoped to the inspected corpus and the run history only (ADR-015).
6. Healthcare runs the AI Doctor Engine on synthetic data with placeholder, unsigned clinical content. No clinical
   validation (deferred by the owner).
7. External provider adapters (OpenAI, Anthropic, Gemini, local) were tested with scripted transports only. The
   hybrid modes were also exercised end to end with Claude playing the model offline (Claude Regression Report).

## 6. Traceability matrix

Status: **Done** = implemented, tested, committed. **Partial** = implemented with a documented limitation.
**Blocked** = needs an owner action. **Deferred** = intentionally not in this release.

### Design 06: Compound foundation

| Requirement | Files | Tests | Status |
|---|---|---|---|
| Typed claims, evidence, receipts, epistemic status | `compound/schemas.py` | `test_claims_and_evidence_have_stable_ids_and_supported_claims_need_evidence` | Done |
| Explicit legacy status mapping; unknown rejected | `schemas.py`, `engines/cpu_nodes.py` | `test_legacy_statuses_map_explicitly_and_unknown_values_are_rejected` | Done |
| Versioned capability registry with manifests | `registry.py` | `test_registry_versions_manifests_and_rejects_duplicates` | Done |
| Policy as a hard filter before capability matching | `registry.py`, `policy.py` | `test_policy_is_a_hard_filter_before_capability_match` | Done |
| Feature flags (environment and tenant) | `policy.py` | `test_feature_flags_from_environment_and_tenant_policies_are_isolated` | Done |
| Deny-by-default disclosure | `policy.py` | `test_disclosure_is_deny_by_default_and_never_releases_credentials` | Done |
| Budgets, operator ceilings, cancellation | `budget.py` | `test_budgets_are_atomic_bounded_by_operator_ceilings_and_cancel_at_deadline` | Done |
| Immutable request context; cache partitioning | `context.py` | `test_request_context_is_immutable_and_partitions_caches_by_scope` | Done |
| Input protocol (safe transformations) | `input_protocol.py` | `test_input_protocol_rejects_unsafe_transformations` | Done |
| Hash-chained, redacted audit | `audit.py` | `test_audit_log_is_hash_chained_and_redacts_secrets` | Done |
| Domain registry reports future domains honestly | `domains.py` | `test_every_future_domain_is_reported_honestly` | Done |
| Credential vault and broker | `credentials.py` | `test_vault_encrypts_binds_tenant_and_origin_and_is_private`, `test_credential_management_requires_admin_in_the_same_tenant` | Done |
| OAuth/OIDC lifecycle | `credentials.py` | Unsupported credential types raise `UnsupportedCredential` | Deferred (ADR-011) |

### Design 01: Meta-Intelligence Orchestrator

| Requirement | Files | Tests | Status |
|---|---|---|---|
| Opt-in orchestration; legacy unchanged | `pipeline.py`, `orchestrator.py` | `test_public_ask_routes_only_explicit_opt_in_and_rejects_combined_specialists`, `test_single_task_orchestration_matches_the_legacy_answer` | Done |
| Intent detection and decomposition | `intent.py`, `planner.py` | `test_compound_prompt_is_decomposed_and_each_section_is_labelled`, `test_compound_request_runs_two_engines_and_labels_sections` | Done |
| Stable plan; standalone response plus sidecar | `planner.py`, `orchestrator.py` | `test_single_task_returns_the_standalone_response_with_a_sidecar_and_a_stable_plan` | Done |
| Contradiction arbitration (never voted away) | `arbitration.py` | `test_aligned_contradictions_are_quarantined_and_both_sides_shown` | Done |
| Targeted follow-up for a resolvable gap | `executor.py` | `test_missing_evidence_triggers_one_targeted_deeper_retrieval` | Partial (overhead, see section 5) |
| Budget exhaustion accounted for | `executor.py`, `budget.py` | `test_budget_exhaustion_accounts_for_every_planned_task` | Done |
| Engine failures scrubbed | `executor.py` | `test_engine_failures_become_scrubbed_receipts` | Done |
| Parallel only for concurrency-safe engines | `executor.py` | `test_concurrency_safe_engines_run_in_parallel_and_merge_in_stable_order` | Done |
| Research mode deepens leading Frontier candidates; no promotion | `executor.py` | `test_research_mode_deepens_leading_frontier_candidates_and_never_promotes` | Done |
| Guard and tenant isolation before any engine | `orchestrator.py` | `test_guard_and_tenant_isolation_apply_before_any_engine` | Done |
| Strict mode | `planner.py` | `test_strict_mode_plans_only_strict_engines_and_refuses_hypothesis_routes`, `test_strict_orchestration_uses_only_literal_evidence` | Done |
| HTTP and OpenAPI parity | `serve.py`, `docs/openapi.json` | Existing contract tests | Done |
| Derive adapter | - | - | Deferred (no adapter exists; C12) |

### Design 02: External and multi-LLM intelligence

| Requirement | Files | Tests | Status |
|---|---|---|---|
| Provider registry (OpenAI, Anthropic, Gemini, local) | `providers.py` | `test_compound_external.py` provider tests | Done (scripted transports only) |
| SSRF and egress controls | `providers.py` | `test_endpoint_validation_blocks_ssrf` | Done (DNS-pinning residual risk) |
| Tenant, data-class and provider gating with receipts | `hybrid.py` | `test_provider_not_allowed_by_tenant_or_data_class_is_denied_with_a_receipt`, `test_hosted_provider_without_a_credential_is_refused` | Done |
| Zero calls when disabled or strict | `hybrid.py`, `orchestrator.py` | `test_disabled_external_or_strict_mode_makes_zero_provider_calls` | Done |
| Modes: cpu_judge, llm_judge, mutual, parallel, cross_critique, collaborative | `hybrid.py` | Mode tests in `test_compound_external.py`; `test_hybrid_cpu_judge_verifies_external_claims_against_the_real_snapshot` | Done |
| Only CPU-verified claims published | `claims.py`, `hybrid.py` | Judge tests; Benchmark section C | Partial (antonymous verbs, section 5) |
| Confirmed counterexample disclosed as a conflict | `hybrid.py` | `test_llm_judge_confirmed_counterexample_discloses_the_conflict` | Done |
| Secrets never reach outputs or audit | `audit.py`, `hybrid.py` | `test_registered_secrets_never_reach_output_or_audit`, `test_secret_values_never_print_or_pickle` | Done |
| Evidence text withheld unless allowed | `hybrid.py` | `test_evidence_text_is_withheld_unless_the_tenant_allows_sharing` | Done |
| Validated input interpreter with fallback | `hybrid.py`, `orchestrator.py` | `test_input_interpreter_is_validated_and_falls_back_deterministically` | Done (experimental) |
| Comparative benchmark against real LLMs | `tools/benchmarks/compound_benchmark.py` | - | **Blocked** (credentials) |

### Design 04: Discovery Seed

| Requirement | Files | Tests | Status |
|---|---|---|---|
| Seed packages with premises, counterevidence and context under a token budget | `discovery/seed.py` | Seed tests in `test_compound_discovery.py` | Done |
| Response validation (foreign evidence, unbound fields) | `seed.py` | Seed validation tests | Done |
| Bounded parallel investigation with lineage | `seed.py` | Investigation tests | Done |
| Tenant-isolated providers; redacted excerpts; injection isolation | `seed.py`, `hybrid.py` | `test_investigation_never_reaches_another_tenants_provider`, `test_investigation_shares_redacted_excerpts_only_when_allowed_and_isolates_injection` | Done |

### Design 03: Discovery Synthesis

| Requirement | Files | Tests | Status |
|---|---|---|---|
| Candidate model from Frontier and Invention | `discovery/candidates.py` | Candidate tests | Done |
| Operators: recombine, alternatives, competing, extend | `synthesis.py` | Operator tests | Done |
| Gate: malformed, circular, duplicate, source-opposing, contradiction, quarantine | `synthesis.py` | Gate tests; Benchmark "trap" corpus | Done |
| Scored, diverse selection; scoped novelty | `synthesis.py` | Scoring tests | Done (ADR-015) |
| Bounded generations; stop reasons | `synthesis.py` | Stop-reason tests | Done |
| Registry engine; orchestrated over a real snapshot | `engines/discovery.py` | `test_orchestrated_discovery_synthesis_over_the_real_snapshot`, `test_orchestrated_synthesis_is_refused_in_strict_mode_and_when_disabled` | Done |
| Formal derivation | - | - | Deferred (C12) |

### Design 05: Adaptive Discovery Bridge

| Requirement | Files | Tests | Status |
|---|---|---|---|
| Diagnostic classification | `discovery/bridge.py` | Diagnosis tests | Done |
| Deterministic, vocabulary-bound repairs | `bridge.py` | Repair tests; Benchmark section B (6/7) | Partial (double inflection) |
| External proposal validation (drift, injection, unbound, duplicates) | `bridge.py` | `test_bridge_validation_rejects_drift_injection_duplicates_and_unbound_proposals` | Done |
| No false recovery; source request on absent coverage | `bridge.py` | Bridge tests; Benchmark (0/3 false recovery) | Done |
| Follow-up after a Frontier shortage in research mode | `executor.py` | `test_frontier_shortage_in_research_mode_triggers_the_bridge_follow_up` | Done |

### Design 07: Domain assistants and human oversight

| Requirement | Files | Tests | Status |
|---|---|---|---|
| Finance: exact minor-unit arithmetic, balance, reconciliation, journal, cash flow, rules, FX with a sourced rate, trace | `assistants/finance.py` | `test_compound_assistants.py` finance tests | Done |
| Finance: actions only through bound approvals; never executed | `assistants/__init__.py`, `oversight.py` | `test_finance_action_creates_a_bound_approval_and_never_executes` | Done |
| Finance refused in strict mode and when disabled | `assistants/__init__.py` | `test_finance_is_refused_in_strict_mode_and_when_disabled` | Done |
| Approvals: payload binding, separation of duties, expiry, escalation, revoked roles | `oversight.py` | `test_approvals_bind_payload_require_humans_and_separate_duties`, `test_approvals_expire_escalate_and_track_revoked_roles` | Done |
| Healthcare: clinical-adapter-v1 contract, red-flag escalation, physician review, audiences | `assistants/healthcare.py` | `test_healthcare_contract_validates_observations_and_engine_output`, `test_urgent_red_flags_are_surfaced_first_and_escalated_without_waiting`, `test_patient_audience_gets_a_separate_presentation` | Done (contract only) |
| Healthcare: Hello Doctor AI physician integration | `assistants/ai_doctor.py` | `test_compound_ai_doctor.py`, `test_unvalidated_healthcare_never_receives_production_requests` | Done (prototype) |
| Healthcare: clinical validation | - | - | Deferred by the owner |
| Disabled assistants never impersonated | `orchestrator.py` | `test_disabled_domain_assistant_is_reported_and_never_impersonated`, `test_healthcare_is_disabled_by_default_and_never_impersonated` | Done |

## 7. Final regression

Command: `python -m pytest -q` with PostgreSQL 16 + pgvector 0.8.0, the cached encoder and
`CPU_LLM_AI_DOCTOR_PATH` set (Python 3.13). Without the AI Doctor Engine, its 6 tests are skipped.

| | Baseline (`876e1aa`) | Final (this branch) |
|---|---|---|
| Passed | 1505 | **1663** (+158 new tests) |
| Failed | 3 | 3 (the same pre-existing failures) |
| Skipped | 57 | 57 |
| xfailed | 3 | 3 |

The three failures are `test_cycle_composition.py::test_document_consumes_cycles_after_style_from_one_snapshot`,
`test_cycle_composition.py::test_document_api_and_prompt_override_and_scope` and
`test_request_pipeline_benchmark.py::test_fresh_corpus_keeps_the_counts_and_drops_known_names`. All three fail
identically on the baseline commit (Roadmap, section 1).

## 8. Pre-merge regression with Claude as the LLM

See the [Claude Regression Report](CPU-LLM_Claude_Regression_Report.md). Fifteen scenarios cover every hybrid mode,
the interpreter, the orchestrator fallback, the seed investigation, the bridge planner, healthcare non-disclosure and
strict mode. They made 23 model calls. There were 0 unsafe publications, and 9 defects were found and fixed, each
with a regression test.

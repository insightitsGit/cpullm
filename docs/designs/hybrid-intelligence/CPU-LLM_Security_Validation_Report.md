# CPU-LLM Compound Intelligence: Security Validation Report

Scope: the `src/cpu_llm/compound/` package (Designs 01-07) and its integration points in `pipeline.py` and
`serve.py`. Method: design review against the handoff's non-negotiables, plus automated tests. Each control below
names the tests that exercise it. This is an engineering self-assessment. **No independent penetration test or
third-party review has been performed.**

## 1. Controls and evidence

| # | Control (non-negotiable) | Implementation | Tests |
|---|---|---|---|
| S1 | Tenant isolation for every engine, cache, credential and artifact | `RequestContext` is built from the authenticated `CallerContext`. The registry filters by tenant policy before an engine is visible. Vault entries are AEAD-bound to tenant, reference, version and origin. Audit export is per tenant. Approvals and receipts carry `tenant_id` | `test_registry_lookups_never_cross_tenants`, `test_guard_and_tenant_isolation_apply_before_any_engine`, `test_feature_flags_from_environment_and_tenant_policies_are_isolated`, `test_investigation_never_reaches_another_tenants_provider`, `test_credential_management_requires_admin_in_the_same_tenant` |
| S2 | External disclosure deny-by-default | `DisclosurePolicy` defaults: `allow_external=False`, no providers, no data classes. `ExternalGateway` checks the feature flag, strict mode, tenant policy, provider allowlist and data classes (health and confidential classes are added automatically for healthcare and finance intents) before every call. Every denial produces a receipt | `test_disclosure_is_deny_by_default_and_never_releases_credentials`, `test_provider_not_allowed_by_tenant_or_data_class_is_denied_with_a_receipt`, `test_disabled_external_or_strict_mode_makes_zero_provider_calls` |
| S3 | Document text is not shared unless allowed | Evidence packets carry IDs only unless `share_document_text` is set. Shared excerpts are redacted and capped at `max_excerpt_chars` | `test_evidence_text_is_withheld_unless_the_tenant_allows_sharing`, `test_investigation_shares_redacted_excerpts_only_when_allowed_and_isolates_injection` |
| S4 | Credentials never reach prompts, logs or outputs | `SecretValue` masks `repr` and refuses pickling. Task envelopes reject credential-like fields. `GLOBAL_REDACTOR` scrubs registered secrets and key/token/JWT patterns from model output, advisory appendices, audit entries and errors | `test_secret_values_never_print_or_pickle`, `test_registered_secrets_never_reach_output_or_audit`, `test_task_envelopes_refuse_credentials_and_fingerprint_identical_work`, `test_audit_log_is_hash_chained_and_redacts_secrets` |
| S5 | Credential storage | AES-256-GCM vault (`EncryptedFileVault`) with a key from `CPU_LLM_VAULT_KEY` or a key file that must not be group- or world-readable. The vault file is written atomically with mode 0600. With no key, storing is refused; there is no plaintext fallback (ADR-012). Credential administration needs an admin role in the same tenant | `test_vault_encrypts_binds_tenant_and_origin_and_is_private`, `test_hosted_provider_without_a_credential_is_refused` |
| S6 | SSRF / egress | Hosted providers must use HTTPS on port 443, a fixed vendor host allowlist, no userinfo, and every resolved address must be public. Redirects are refused and responses are size-capped. Local endpoints are disabled unless the operator enables them | `test_endpoint_validation_blocks_ssrf` |
| S7 | Strict-evidence mode keeps its external-call restrictions | Strict mode plans only strict engines, sets `hybrid=None` and refuses every hypothesis route, synthesis, bridge and assistant | `test_strict_mode_plans_only_strict_engines_and_refuses_hypothesis_routes`, `test_strict_orchestration_uses_only_literal_evidence`, `test_orchestrated_synthesis_is_refused_in_strict_mode_and_when_disabled`, `test_finance_is_refused_in_strict_mode_and_when_disabled` |
| S8 | Model output cannot override policy | Model output is parsed into a fixed schema, and unknown fields are rejected. Only CPU-verified claims are published; agreement between models is never treated as evidence. Interpreter output is validated, with a deterministic fallback. Seed responses that cite evidence IDs outside the package are rejected | `test_llm_judge_confirmed_counterexample_discloses_the_conflict`, discovery seed validation tests in `test_compound_discovery.py` |
| S9 | Prompt injection | Source text is sent as quoted data inside a delimited packet. Injection markers in bridge proposals are rejected. Proposals must stay within the corpus vocabulary and must not drift from the objective | `test_bridge_validation_rejects_drift_injection_duplicates_and_unbound_proposals`, `test_investigation_shares_redacted_excerpts_only_when_allowed_and_isolates_injection` |
| S10 | No autonomous consequential financial or clinical actions | Finance actions create a payload-bound `finance.action` approval and are never executed; no write adapter exists. Healthcare output is "considerations for clinician review" with a mandatory `healthcare.review` approval | `test_finance_action_creates_a_bound_approval_and_never_executes`, `test_approvals_bind_payload_require_humans_and_separate_duties`, `test_approvals_expire_escalate_and_track_revoked_roles` |
| S11 | No unbounded execution | `ExecutionBudget` caps rounds, calls, deadline, tokens and cost under operator ceilings. Reservations are thread-safe. A `CancellationToken` is checked at every stage. Synthesis has generation and plateau limits; the bridge has an iteration limit | Budget tests in `test_compound_foundation.py`, synthesis stop-reason tests in `test_compound_discovery.py` |
| S12 | No promotion of hypotheses to facts | Discovery candidates are `UNVERIFIED_HYPOTHESIS` with `promotion: blocked`. Nothing writes hypotheses back to a knowledge base | Discovery candidate tests |
| S13 | Audit integrity | The append-only audit log is hash-chained, redacted and exported per tenant | `test_audit_log_is_hash_chained_and_redacts_secrets` |

## 2. Residual risks and limitations

1. **DNS rebinding (time of check vs time of use).** `validate_endpoint` resolves the host, and `urllib` resolves it
   again when it connects. The fixed vendor host allowlist limits exposure to the vendors' own DNS. Pinning the
   connection to the validated address is recommended before custom hosts (`extra_hosts`) are enabled in
   multi-tenant deployments.
2. **Regex redaction is best-effort.** It covers registered secrets exactly and common key formats by pattern.
   Unregistered secrets in unusual formats could pass. Operators should register every secret with the broker.
3. **Lexical verifier.** Antonymous-verb contradictions are not labelled `contradicted` (see the Benchmark Report,
   section 4). The claim is still not published, so this is a transparency gap, not an unsafe publication.
4. **Prompt injection.** Delimiting and schema validation reduce the risk but cannot remove it. The controls make
   injected output harmless: it can only be published if it passes CPU verification against tenant sources.
5. **OAuth/OIDC** credential types are not implemented. They fail closed (ADR-011).
6. **Local vault key management** is the operator's responsibility. Hosted deployments should implement
   `SecretStore` over a managed secret manager.
7. **No real provider traffic** was exercised. All provider tests use scripted transports.

## 3. Escalations

- **Hello Doctor:** the private repository could not be attached to this session (the request was refused by the
  session's access policy). This was not worked around. The healthcare capability ships unvalidated, disabled by
  default, behind the `healthcare_assistant` feature, and fails closed unless an operator configures
  `CPU_LLM_HELLODOCTOR_MODULE`. Clinical validation needs owner access and clinician-reviewed fixtures.
- **Independent review:** a third-party security review of the credential vault and egress controls is recommended
  before external providers are enabled in production.

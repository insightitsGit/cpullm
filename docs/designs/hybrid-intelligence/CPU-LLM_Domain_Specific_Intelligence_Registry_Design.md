# CPU-LLM Domain-Specific Intelligence Registry and Routing
Design 07 | v0.1 | 2026-12-02 | Proposed, pending implementation and validation

## Purpose
Extend Design 06 with pluggable Financial Intelligence Assistant and Healthcare Intelligence Assistant capabilities. These are domain-specific compositions of intelligence engines, not autonomous professionals. Preserve CPU-first evidence boundaries, tenant isolation, and existing behavior. Human accountability is mandatory for consequential decisions.

## Registry and routing
Extend the existing Capability Registry rather than introducing a competing orchestrator. Each assistant manifest declares ID, version, domain, supported intents, exclusions, input/output schema, dependencies, evidence sources and versions, required roles, data classifications, jurisdiction, validation status, risk tier, approval policy, latency/cost limits, health status and fallback behavior. Register only authenticated, reviewed manifests; enable per tenant and pin versions per execution. Disabled or unvalidated capabilities cannot receive production requests.

After authentication and input interpretation, the Meta-Orchestrator identifies domain and risk, validates intent against original input, filters eligible assistants by policy and constructs a bounded execution DAG. Mixed requests may activate both assistants with isolated contexts; only authorized, necessary derived results may cross domains. Ambiguous high-risk requests require clarification. No general LLM fallback may impersonate a disabled specialist or bypass its approval policy. Unsupported requests return limitations or escalate.

## Financial Intelligence Assistant
Inventory and reuse existing finance ledger and guardrail nodes; confirm interfaces before integration. Support ledger reconciliation, balance checks, variance analysis, cash-flow summaries and policy checks. Use exact decimal or integer minor-unit arithmetic with explicit currency, scale, rounding policy, exchange-rate source/time and accounting period. Never silently coerce binary floats or mix currencies. Preserve source transaction IDs, calculation trace, reconciliation differences and rule versions. LLMs may interpret requests or explain verified results, but numeric fields are rendered from validated computation, not generated text. Missing or conflicting records trigger abstention or review. No autonomous payments, trades, filings or ledger changes; separate read-only analysis from approved write adapters.

## Healthcare Intelligence Assistant
Integrate the Hello Doctor deterministic clinical decision graph through a versioned adapter; verify actual interfaces and licensing before reuse. Accept authorized clinical observations with units, timestamps, source and missingness. Return supported differential considerations, evidence, rule path, limitations, red flags and recommended clinician review. Determinism means reproducibility, not guaranteed clinical correctness. No autonomous diagnosis, prescribing or treatment orders. Escalate urgent red flags promptly using reviewed safety rules; do not delay urgent care for routine approval. Patient-facing and clinician-facing outputs require separate policies. Protect health data, minimize external model context and disable external transfer unless explicitly authorized and legally appropriate. Validate clinical scope, population, contraindications and guideline freshness with qualified clinicians before deployment.

## Human-in-the-loop protocol
Risk policy classifies read-only low-risk analysis, review-required recommendations and consequential actions. Return structured results with status (verified computation, evidence-supported, uncertain, unsupported, review required), evidence references, limitations, provenance and approval requirements. For consequential actions, create a pending approval bound to tenant, actor, exact action/payload hash, evidence snapshot, policy version, expiry and required reviewer role. Display the proposed action, rationale, uncertainty and consequences. Denial, expiry, changed payload or revoked permission blocks execution; revalidate immediately before any approved action. Enforce idempotency, separation of duties where required and immutable access-controlled audit events. LLM output cannot grant approval. Initial release is read-only; write adapters are a separate gated milestone.

## Integration contract
Reuse Design 06 task/result envelopes and add domain_id, assistant_version, risk_tier, evidence_snapshot, review_status and approval_ref. Keep credentials in the existing broker, never in manifests or prompts. Use least privilege, tenant-scoped data access, encryption, redacted logs and explicit retention policies. Mobile and web clients share the same server-side authorization and review workflow. API-key support first; OAuth/OIDC compatibility remains optional future work.

## Implementation and commercial milestones
1. Inventory finance and Hello Doctor implementations; map existing interfaces and identify gaps without duplicating nodes.
2. Extend registry and deterministic routing; implement mock adapters and cross-domain isolation tests.
3. Integrate read-only finance assistant; benchmark against trusted accounting fixtures and independent calculations.
4. Integrate healthcare assistant in a controlled clinician-reviewed environment; validate intended use and applicable regulatory/privacy obligations.
5. Implement shared review workflow, audit export, role policies and user-facing evidence display.
6. Run separate finance and healthcare pilots; compare task success, cost, latency, error rates, abstention and reviewer workload against appropriate baselines. Market only validated capabilities.

## Release gates
Finance: exact agreement with reference arithmetic under defined rounding rules; reconciliation invariants; adversarial numeric, currency and missing-data tests; no unsupported numeric claims. Healthcare: clinician-reviewed representative and edge-case evaluations, red-flag sensitivity, contraindication and missing-data tests, documented limitations and approval by responsible clinical reviewers. Both: routing accuracy, cross-tenant isolation, unauthorized action rejection, approval replay/expiry tests, prompt-injection resistance, evidence traceability and regression tests. Thresholds must be agreed before pilots; no claim of zero errors or regulatory approval from deterministic execution alone.

## Non-goals
Replacing physicians or accountants, guaranteeing correctness from deterministic execution, autonomous high-stakes actions, or claiming production readiness before validation. Future legal, engineering and scientific assistants may use the same registry contract after domain-specific review.

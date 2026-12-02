# CPU-LLM Compound Intelligence Architecture
Design 06 | v0.2 | 2026-12-02 | Proposed architecture, pending implementation and validation

## Purpose
Extend CPU-LLM into a compound intelligence platform without replacing its CPU-first evidence engine. Language models are optional collaborators, not authorities. This umbrella design coordinates the five companion designs in this directory: Meta Orchestration, External Intelligence, Discovery Synthesis, Discovery Seed Node, and Adaptive Discovery Bridge. Preserve existing public behavior unless explicitly opted in.

## Architecture
```mermaid
flowchart TD
 U[User] --> G[Authentication and PrismGuard]
 G --> I[Input Intelligence]
 I --> O[Meta Intelligence Orchestrator]
 R[Capability Registry] --> O
 P[Provider Registry] --> O
 O --> D[Deterministic and symbolic engines]
 O --> L[Optional multi LLM adapters]
 O --> X[Other intelligence domains]
 O --> A[Domain-specific assistants]
 A --> H[Human review and approval policy]
 H --> V
 D --> V[Evidence and policy verification]
 L --> V
 X --> V
 V --> O
 V --> S[Verified response rendering]
 K[Credential broker] --> L
```
The feedback edge represents bounded iterations; each execution round is an acyclic task graph. One authorized snapshot and one response owner per request. No recursive public ask. Strict evidence mode bypasses learned interpretation and generation.

## Input Intelligence Protocol
After authentication, preserve the original prompt and its hash. An optional LLM receives only the permitted prompt, relevant capability descriptions and a versioned JSON schema. It returns structured interpretation, never a user-facing answer. CPU-only parsing remains available.
Request envelope: schema_version, request_id, original_input, locale, allowed_capabilities, response_schema, context_budget.
Response envelope: schema_version, request_id, normalized_input, correction_spans, intents, objectives, entities, relationships, subquestions, constraints, assumptions, ambiguities, missing_information, suggested_domains, rationale, confidence.
Validate types, size, enumerations, request binding and source spans. Preserve negation, numbers, units and user constraints. Reject unsupported transformations, ask clarification for material ambiguity, or fall back to deterministic parsing. Model confidence is not calibrated evidence. Suggestions cannot authorize execution or data access.

## Capability registry and orchestration
Each engine declares a stable ID/version, domain, supported task types, input/output schema, required evidence, dependencies, resource requirements, estimated latency/cost, limitations, failure codes, verification strategy, permissions and compatibility with other engines.
The orchestrator classifies the task, filters eligible engines by policy, ranks plans using measured utility and cost, builds a bounded DAG, executes independent branches concurrently, validates outputs and resolves contradictions. Retry only when measurable progress is possible. Enforce deadlines, token/cost ceilings, concurrency, cancellation and duplicate detection. Record plan, versions, evidence references, decisions and stop reasons. Adaptive routing may learn from offline evaluations, but cannot override hard policy or verification. Use deterministic tie-breaking and replayable recorded model outputs; external calls themselves are not deterministic.

## Intelligence domains
- Deterministic: authorized retrieval, relation traversal, evidence checking and existing ChorusGraph.
- Generative: optional external or local LLM interpretation, hypotheses, critique and rendering.
- Probabilistic: Bayesian inference and calibrated uncertainty; evaluate assumptions and calibration.
- Causal: causal graphs, interventions and counterfactuals; distinguish identification from correlation.
- Evolutionary: hypothesis mutation, recombination and selection; extend Discovery Synthesis.
- Adaptive: contextual routing and feedback learning; offline evaluation before deployment.
- Symbolic: formal logic, rule inference, theorem proving and constraint satisfaction; reuse existing Derive and specialist nodes where appropriate.
- Optimization and planning: search, scheduling, goal decomposition and constrained optimization.
- Perceptual: image, audio and spatial interpretation with provenance and uncertainty.
- Analogical and collective reasoning: cross-domain transfer and multi-agent critique; investigate overlap with existing nodes.
- Neuro-symbolic integration: connect learned representations to explicit reasoning and verification.
These are capability families, not mandatory new services. Algorithm selection and incremental benefit require research; do not claim all are implemented.

## Multi-LLM provider registry
Support simultaneous user-configured GPT, Claude, Gemini and local model endpoints through a provider-neutral adapter extending the existing ExternalLLMFallback rather than duplicating it. Each provider instance has tenant scope, provider/model/version, endpoint policy, capabilities, credential reference, allowed data classes, enabled roles, rate limits, token limits, timeouts and cost ceiling. Multiple instances of the same provider are allowed. Role assignments are configurable and benchmark-driven, not vendor stereotypes.
Modes: single provider, parallel independent responses, sequential collaboration, cross-model criticism, mutual judgment and CPU-only. Normalize model outputs into typed claims with provenance, assumptions and evidence requests. CPU verification classifies supported, contradicted, partial, insufficient evidence or independently verified computation. Consensus is not proof; absence of evidence is not falsity. Preserve disagreement and abstain when warranted. Hypotheses remain unverified and separate from factual storage.

## Secure credential lifecycle
Credentials are never included in prompts, registry payloads, logs, traces, source code, repository files or client-visible responses. Registry stores opaque credential references only. Authenticate the caller and authorize tenant-scoped credential management separately from inference. Use TLS for submission and provider calls; redact secrets at ingestion and telemetry boundaries. UI shows masked metadata only, not secret retrieval.
For hosted deployments use a managed secret manager or vault with workload identity and least privilege. For local appliances use OS credential storage or an encrypted vault with a separately protected key; never silently fall back to plaintext files. Encrypt at rest using authenticated encryption and managed key rotation where applicable. Isolate tenants and provider instances. Backups must preserve encryption and access policy.
Credential types: API key, supported OAuth/OIDC-derived access token, workload identity, or local endpoint without credentials where explicitly allowed. OIDC authenticates identities; an ID token is not automatically a provider API access token. Use provider-supported OAuth authorization or token exchange/workload federation where available; validate issuer, audience, signature, expiry and nonce/state as applicable. Use PKCE for supported interactive authorization flows. Request minimal scopes. Store refresh tokens only when necessary in the vault; prefer short-lived access tokens in memory, refresh before expiry with bounded retries and revoke on disconnect. Never forward an incoming user ID token to an unrelated provider. Provider adapters declare supported auth mechanisms; unsupported OIDC configurations fail closed rather than pretending compatibility.
Lifecycle: authorize create/update -> validate provider configuration -> securely store secret -> test minimal permitted connection -> activate reference -> rotate/revoke/delete. Audit actor, tenant, provider, operation, timestamp and outcome without secret values. Rotation should atomically switch references after validation; revoke old credentials when supported. On expiry or failure, disable affected calls and use permitted alternatives or CPU-only fallback. Never retry authentication indefinitely.
Prevent SSRF and credential exfiltration: validate endpoint allowlists, restrict redirects and private network access except explicitly configured local adapters, bind credentials to approved provider origins, and enforce egress policy. External data transfer requires tenant policy, minimal necessary context, redaction and prompt-injection defenses. Provider output is untrusted. No provider may change permissions, budgets or credential configuration.

## Execution contracts and failure behavior
Task envelope: task_id, parent_id, snapshot_id, capability_id, typed_input, evidence_refs, deadline, budget, policy_ref. Result: status, typed_output, claims, evidence_refs, assumptions, uncertainty, usage, errors, provenance. Credential resolution happens only inside the authorized adapter, never in task envelopes. Validate outputs before downstream use. On malformed response, timeout, exhausted budget or provider failure, preserve verified CPU results and report limitations. No automatic promotion of research hypotheses into factual knowledge.

## Implementation milestones
1. Inventory existing nodes and reconcile this umbrella design with the five companion documents; freeze versioned schemas and backward compatibility tests.
2. Implement capability registry and deterministic plan execution with strict-evidence bypass.
3. Implement credential broker, tenant-scoped provider registry and API-key adapters; add provider-supported OAuth/OIDC flows after compatibility checks.
4. Add optional input interpreter and multi-provider collaboration, claim verification and bounded feedback.
5. Integrate Discovery Seed, Synthesis and Adaptive Bridge; benchmark new intelligence domains individually before enabling them.
6. Evaluate adaptive routing offline, then opt-in rollout; update README to distinguish shipped features from roadmap.

## Acceptance and evaluation
Compare CPU-only, single LLM, multi-LLM and compound plans on identical authorized snapshots and tasks. Measure factual support, contradiction detection, abstention quality, intent preservation, calibration, task success, latency, CPU/GPU usage, token cost and reproducibility. Use ablations to justify each domain. Research novelty is not established by model agreement.
Security tests: cross-tenant credential access, secret leakage in prompts/logs/errors, unauthorized egress, malicious provider output, expired/revoked tokens, wrong issuer/audience, rotation, backup recovery, cancellation and budget enforcement. Verify strict mode makes no external calls, disabled providers are never contacted, and no secrets are committed. Verify schema-invalid input falls back or abstains and all five companion designs retain their evidence boundaries.
Release gate: no unverified claims presented as verified, no unauthorized secret/data disclosure in tests, and measurable improvement over appropriate baselines. Exact thresholds and algorithms require benchmark evidence and owner approval.

## Domain-specific intelligence assistants
Design 07 ([Domain-Specific Intelligence Registry and Routing](CPU-LLM_Domain_Specific_Intelligence_Registry_Design.md)) extends the Capability Registry with Financial and Healthcare Intelligence Assistants. Route by validated intent, eligibility, risk and tenant policy. Reuse existing finance nodes and Hello Doctor clinical decision graphs through versioned adapters after interface review. Human review and approval are mandatory for consequential decisions; no autonomous clinical or financial actions. Initial integrations are read-only and require domain-specific validation before commercial release. API keys are the initial credential priority; provider-specific OAuth/OIDC verification is deferred. Design 07 defines integration, approval and release gates.

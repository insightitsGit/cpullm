# CPU-LLM Master Implementation Roadmap

Compound Intelligence Platform: Designs 01-07 in this directory.
Status of each requirement lives in the traceability matrix below and in
[CPU-LLM_Implementation_Status.md](CPU-LLM_Implementation_Status.md).

## 1. Baseline (Phase 0)

| Item | Value |
|---|---|
| Target branch | `car-driving-architecture-with-gpt` = `main` (`4817b2e`) + 7 design documents (`876e1aa`) |
| Work branch | `claude/cpullm-master-implementation-xlk0se`, fast-forwarded to `876e1aa` before any change |
| Baseline commit | `876e1aa` (code identical to `main` `4817b2e`) |
| Concurrent changes | None: the target branch differs from `main` only by the seven design documents |
| Runtime | Python 3.13, PostgreSQL 16 + pgvector 0.8.0 (built from source; the distro package is 0.6), cached `all-mpnet-base-v2` |
| Baseline tests | **1505 passed, 3 failed, 57 skipped, 3 xfailed** in 93 s (`pytest -q`, database available) |
| Pre-existing failures | `test_cycle_composition.py` x2 (mock expects one snapshot read, code reads twice); `test_request_pipeline_benchmark.py` (expects fixture id `...gold-v2-fresh`, file says `v3`). Not caused by this work; left untouched at the time. Resolved 2026-12-03: a document's diagnostic Nammade scan now reuses the document's snapshot, and the test expects the generator's `v3-fresh` contract |
| `cpu-llm-doctor` | all required checks pass; warnings: relative state dir, no spaCy model (Frontier/Deepen use the regex reader) |

## 2. Architecture inventory

**Existing (reused, not replaced).**

| Area | Implementation | Reuse in the compound platform |
|---|---|---|
| Public entry | `pipeline.Appliance.ask` - ordered specialist dispatch, one specialist per call | Unchanged; new opt-in `orchestration`/`hybrid` parameters branch off before dispatch |
| Ordinary graph | ChorusGraph: guard, retrieve, six channels, catalog, spans, think, cognize, grammar, shine, model01, reply | `core.answer` adapter via `_ask_single` |
| Compound prompts | `request_planner.separate_request` / `dispatch_request` | Reused for decomposition |
| Strict evidence | `strict_evidence.answer` | `core.strict_evidence` adapter; only engine eligible under strict mode |
| Math / Compute | `math_node.execute_math` (independent re-check) | `symbolic.math` |
| Rule inference | `inference.execute_inference` | `symbolic.inference` |
| Frontier / Deepen | `frontier.execute_frontier`, `deepen.execute_deepen` | `discovery.frontier`, `discovery.deepen`; Discovery Seed and Synthesis consume Frontier candidate objects |
| Invention / CrossDomain / Constraint Check | `invention.execute_invention`, `crossdomin.execute_cross_domain` | `discovery.invention`, `analogical.cross_domain` |
| Documents | `document_workflow.execute_document` | `presentation.document` |
| Finance | `finance/` RefundProof, LedgerCovenant, Ledgerlock (scaled-integer arithmetic), payment policy (`prismagenticpay`) | `finance.checks` adapter; Financial Assistant reuses `finance.money` semantics with `Decimal` |
| External LLM | `external_fallback.ExternalLLMFallback` (single-turn, `external_unverified`) | Unchanged; providers can wrap its `generate` callable |
| Access | `access.CallerContext`, `source_allowed`, namespaces per tenant | `RequestContext` is built from the authenticated `CallerContext` |
| HTTP | `serve.py` stdlib server, `_ASK_FIELDS`, `docs/openapi.json` | New fields added to both; contract test enforces parity |
| Derive | `derive_node.py`, `derive_kb.py` (milestones 1-4) | **No public ask adapter**: not registered (Design 01 requires adapter + integration tests first) |
| Healthcare | Fictional strict-evidence demo in `examples/healthcare` | No clinical reasoning engine in this repository |

**Missing before this work:** capability registry, typed task/result/claim contracts, shared budgets and
cancellation, tenant policy for capabilities, disclosure policy, provider registry, credential vault, claim
verification of external text, discovery packaging/synthesis/bridge, domain assistants, approval workflow.

## 3. Dependency graph

```mermaid
flowchart LR
  P0[Phase 0 audit] --> P1[Phase 1 foundation: schemas, registry, policy, budgets, context, input protocol, oversight]
  P1 --> P2[Phase 2 meta-orchestrator]
  P1 --> P3[Phase 3 providers, credentials, hybrid judgment]
  P2 --> P3
  P3 --> P4[Phase 4 Discovery Seed]
  P2 --> P4
  P4 --> P5[Phase 5 Discovery Synthesis]
  P5 --> P6[Phase 6 Adaptive Bridge]
  P3 --> P6
  P1 --> P7[Phase 7 domain assistants + HITL]
  P2 --> P7
```

Module map (`src/cpu_llm/compound/`): `schemas`, `budget`, `context`, `domains`, `policy`, `registry`, `audit`,
`input_protocol`, `oversight` (Phase 1); `intent`, `ledger`, `planner`, `executor`, `arbitration`, `orchestrator`,
`services`, `engines/cpu_nodes` (Phase 2); `providers`, `credentials`, `claims`, `hybrid` (Phase 3);
`discovery/seed` (Phase 4); `discovery/synthesis` (Phase 5); `discovery/bridge` (Phase 6); `assistants/` (Phase 7).

## 4. Design conflicts and resolutions

| # | Conflict | Resolution |
|---|---|---|
| C1 | Handoff names `car-driving-architecture-with-gpt`; the session may push only to `claude/cpullm-master-implementation-xlk0se` | Work branch fast-forwarded to the target branch; one commit series per phase on the work branch; nothing merged to `main` |
| C2 | Design 01 orchestrator vs proposed Reversal Research coordinator vs Design 03 "coordinator beneath" | One outer coordinator; Synthesis, Bridge and assistants are registry engines (ADR-001) |
| C3 | Design 01 "no recursive public ask" vs reuse | Adapters call internal executors (ADR-002) |
| C4 | Public one-specialist-per-call rule vs multi-engine plans | Rule kept for flags; prompt-level decomposition only inside orchestration (ADR-008, ADR-009) |
| C5 | Design 02 claim statuses vs existing `answer_status` vocabulary | Explicit mapping, unknown rejected (ADR-004) |
| C6 | Design 01 budgets (3 rounds/12 calls/30 s/2 parallel) vs Design 02 (2 external calls/2 rounds/8k+2k tokens) vs Design 03 (120 s, 6 calls) | Unified `adaptive` and `research` presets in `budget.DEFAULT_LIMITS`, all capped by operator ceilings |
| C7 | Design 06 "extend ExternalLLMFallback" vs keeping its contract | Composition, not modification (ADR-010) |
| C8 | Design 06 full OAuth/OIDC lifecycle vs handoff "API keys first" | API keys implemented; OAuth/OIDC types fail closed (ADR-011) |
| C9 | Thread safety of the appliance | DB engines serial (ADR-003) |
| C10 | Design 07 "approval mandatory" vs "do not delay urgent care" | Urgent escalation notifies immediately; approval gates actions only (ADR-014) |
| C11 | Hello Doctor integration required, code unavailable | Versioned adapter contract; capability disabled; blocker escalated (ADR-013) |
| C12 | Derive "where applicable" in Designs 01/03 | No Derive adapter exists; Synthesis reports formal derivation as `unknown` unless the Math node can check a numeric consequence |

## 5. Escalations to the project owner

1. **Hello Doctor access** (blocker for Phase 7 healthcare validation): the private repository could not be attached
   in this session. Grant access or provide the package and its interface documentation.
2. **Provider credentials for comparative benchmarks**: configurations 2-5 of the benchmark plan need real GPT,
   Claude and Gemini keys and an approved spend limit. They were not run; see the Benchmark Report.
3. **Clinical and financial validation**: release gates require clinician-reviewed and accountant-reviewed fixtures
   with agreed thresholds; none exist yet.
4. **ADR-010** interpretation of "extend ExternalLLMFallback" needs confirmation.
5. **Pre-existing test failures** (3) in cycle composition and benchmark fixtures should be triaged by their owners.

## 6. Delivery status

All seven phases are committed on the work branch (see the Implementation Status, section 1). Reports:
[Benchmark](CPU-LLM_Benchmark_Report.md), [Security Validation](CPU-LLM_Security_Validation_Report.md).
ADR-016 to ADR-019 record decisions taken during Phases 5-7 and the benchmark.

## 7. Traceability matrix

Status legend: **Done** = implemented, tested, committed. **Partial** = implemented with a documented limitation.
**Blocked** = needs an owner action. **Deferred** = intentionally not in this release.

See section 6 of [CPU-LLM_Implementation_Status.md](CPU-LLM_Implementation_Status.md) for the full requirement-level
matrix (requirement -> files -> tests -> status). It is maintained there so that it is updated in one place.

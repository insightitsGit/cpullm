# SUN current-main integration — stage 1

Date: 2026-12-29

## Scope

This branch is based directly on the current default branch `main` and is intentionally not a merge of the divergent competition branch.

Stage 1 ports the SUN semantic compiler foundations as additive modules:
- proof-oriented logical compiler;
- semantic atom extensions;
- semantic query graph and source structure helpers;
- semantic blueprint and request-local reference helpers;
- compositional/modal helper modules;
- KB lexicon and query dictionary support;
- bounded deep-trace instrumentation;
- blueprint type data.

The new compiler is inert by default. Both `CPU_LLM_SUN_RELATION_COMPILER=1` and `CPU_LLM_LOGICAL_COMPILER=1` are required for relation-compiler activation. This stage does not change the default request route, public response path, source index, or production answer authority.

## CI

Workflow: `.github/workflows/sun-main-integration.yml`

Run: https://github.com/insightitsGit/cpullm/actions/runs/52542928183

It runs:
1. SUN compiler shadow import/source-digest smoke tests.
2. Existing condition-binding and reasoning-context regressions.

## Next stages

1. Complete compiler and adversarial unit coverage on current main.
2. Port source-compilation persistence and the scoped logical binding adapter, retaining exact source hash/span replay and the shared deductive verifier.
3. Add a separate feature-flagged SUN-first semantic route after existing guards and request eligibility checks. Preserve specialist nodes and the original final audit/response pipeline.
4. Re-run the paired competition on this branch against current-main baseline, then add independent held-out language and matched end-to-end cohorts.
5. Measure p50/p95 latency, CPU, memory, evidence recall, proof soundness, proof completeness, and abstention quality.
6. Only after acceptance, change the default for the validated eligible request class. No universal route is assumed.

## Explicit non-goals

- No merge of the research branch's 176-commit delta.
- No changes to PrismGuard, VectorPrism, PrismResonance, or the existing specialist node implementations.
- No bypass of source ACLs, source hashes, proof replay, final auditing, clarification, strict evidence, temporal scope, or other protected request paths.
- No production default change in stage 1.

## Stage 2 update

The current-main branch now also contains the scoped logical-binding adapter, the shared condition-binding evaluator extraction, qualified-relation/source-graph support, and the associated compiler/binding adversarial tests. These remain additive and feature-gated; the public answer path is not yet changed.

Successful CI run: https://github.com/insightitsGit/cpullm/actions/runs/52543835985

Verified in that run:
- compiler shadow smoke tests passed;
- logical compiler and contextual binding tests passed;
- existing condition-binding and reasoning-context regressions passed.

The first contextual-binding CI attempt failed at collection because `semantic_hops` was not yet ported. Its missing dependencies were added, and the subsequent full stage-2 run passed. The failure and correction are preserved in CI history rather than hidden.

Stage 3 now adds the post-engine semantic-node shadow adapter and its eligibility/integrity tests. That stage remains pending its own CI result.

## Stage 3 update

The post-engine SUN semantic-understanding adapter and its candidate-integrity tests are now ported. The current-main pipeline has the opt-in attachment point; the existing answer remains authoritative and SUN receipts remain `promotion=blocked`, `index_write=false`.

Successful CI run: https://github.com/insightitsGit/cpullm/actions/runs/52544630186

Verified:
- compiler smoke tests passed;
- logical compiler and contextual binding tests passed;
- SUN semantic-node eligibility, source-integrity, and shadow-contract tests passed;
- existing condition-binding and reasoning-context regressions passed;
- pipeline import smoke test passed.

One earlier stage-3 CI attempt included the entire `tests/test_pipeline.py` suite without its required PostgreSQL service. It produced 9 passes and 24 environment-related storage errors. This was not a SUN failure. The workflow now runs the existing DB-independent regression suites plus a pipeline import smoke test. A proper full pipeline run still needs the project's PostgreSQL test service configured.

## Current decision

The SUN compiler, scoped binding, and post-engine shadow adapter now build and pass the targeted current-main CI checks. The request route remains opt-in: no default flag was changed and no SUN candidate is promoted to the public answer. Before enabling it by default, add a matched end-to-end test with PostgreSQL and explicit protected-path coverage, then measure the runtime/resource impact. This is intentionally not a production-default switch.

## PostgreSQL pipeline baseline finding

The first full PostgreSQL-backed `tests/test_pipeline.py` run on the integration branch reported 24 passed and one failed:
`test_stored_proposition_is_realized`.

A separate run against unmodified `main`, using the same Python version, PostgreSQL/pgvector service, frozen spaCy model, and dependency installation, reproduced the exact same failure:
`assert None == 'No patient may discontinue therapy.'`.

Therefore this is a pre-existing baseline failure, not a regression introduced by the SUN port. The integration workflow now:
- runs the remaining pipeline suite on both main and the integration branch;
- explicitly checks whether the known baseline failure reproduces on main;
- continues to the PostgreSQL-backed SUN challenge and paired 654-case competition.

The baseline defect remains an independent issue and is not being silently attributed to SUN or marked as fixed.

## Matched PostgreSQL end-to-end protocol

`tests/test_sun_end_to_end_postgres.py` runs the frozen 40-case natural-language challenge through the application with PostgreSQL/pgvector enabled.

For each case it:
1. Stores the source rule once in the test tenant.
2. Restricts the caller to that exact source document.
3. Runs Main through `app.ask` with the SUN post-engine flag disabled.
4. Runs SUN through the authenticated `app.semantic_understanding` entry point using the same tenant, request, stored corpus, and source scope.
5. Repeats SUN to check determinism.
6. Replays source evidence hashes/spans, checks abstentions and false proofs, and compares the source-index snapshot before and after.
7. Separately exercises the actual post-engine `app.ask` shadow hook and checks that enabling it does not change the public answer.

The E2E report stores Main's answer status/text/audit/evidence alongside SUN's proof receipt for each case. The gold labels are only used by the evaluator.

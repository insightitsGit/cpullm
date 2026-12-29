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

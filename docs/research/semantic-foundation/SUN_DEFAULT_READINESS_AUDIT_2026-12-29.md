# SUN default-path readiness audit — 2026-12-29

## Executive decision

**Do not switch the current `main` branch to SUN as the default request path yet.** The 654-case competition is strong evidence that SUN's semantic compiler/admission path is better than Main's current path on the tested logical and natural-language tasks. It is not yet a valid release comparison against the repository's current `main` branch, and it does not establish that SUN is a better general-purpose AI engine.

Recommended target architecture, subject to the gates below:

- Keep the existing CPU-LLM graph, retrieval, PrismGuard, VectorPrism, PrismResonance, specialist nodes, shared deductive verifier, final audit, and response path.
- Make SUN the preferred semantic compilation/front-door path for eligible evidence-based reasoning requests.
- Preserve existing nodes as downstream specialists and fallback paths. SUN should compile/bind the request and nominate typed work; it should not replace unrelated node responsibilities.
- Keep the original engine's evidence, scope, proof replay, safety, and finalization contracts authoritative.
- Roll out first in shadow mode, then by a guarded feature flag, and only then consider making the SUN route the default for the eligible request class.

## 1. What the completed competition proves

The paired competition completed 654 cases on branch `research/sun-reasoning-evaluation`, with Main (M), SUN (S), and B0 evaluated on identical case inputs:

| Cohort | B0 | Main | SUN |
| --- | ---: | ---: | ---: |
| 600 controlled ground-logic cases | 36.7% | 87.3% | **100.0%** |
| 14 natural-language diagnostic cases | 50.0% | 50.0% | **92.9%** |
| 40 frozen natural-language challenge cases | 35.0% | 35.0% | **82.5%** |

The benchmark report records deterministic repeated executions, zero false-positive proofs, zero evidence-integrity failures, and 75 existing SUN regression tests passed (659 subtests). The challenge cohort's seven misses were safe abstentions. The 40-case challenge was manually authored and not independently externally annotated; the 14-case cohort is diagnostic, not representative.

Run: https://github.com/insightitsGit/cpullm/actions/runs/52538713011

Artifact: https://github.com/insightitsGit/cpullm/actions/runs/52538713011/artifacts/18150369701

Competition report: [SUN_MAIN_COMPETITION_AUDIT_2026-12-29.md](SUN_MAIN_COMPETITION_AUDIT_2026-12-29.md)

## 2. Critical branch-provenance finding

At this audit, the repository refs were:

- Current default `main`: `b4cc803074044ed2178da823b3fbf88410f17091`
- Competition branch head: `3693c84bdcd64757fba3b2dec14c8b6d5026152d`
- Merge base: `c9b7d5f78c0ffa22b154c1fb9280e21f9d361079`

GitHub reports the branches as **diverged**, with the competition branch 176 commits ahead and 110 commits behind `main`. The comparison contains many production/runtime changes on the competition branch, including new `logical_compiler.py`, `logical_binding.py`, `semantic_query_graph.py`, `semantic_blueprint.py`, `semantic_chain.py`, `semantic_contract.py`, and changes to `pipeline.py`, `scenario_context.py`, and `condition_binding.py`.

The earlier statement that the competition branch did not change production code was relative to its own evaluation base, not relative to today's `main`. This distinction matters. The 654-case result compares Main and SUN inside the competition branch's code state. It does **not** establish that the current default branch can simply turn on SUN and retain all current behavior.

Therefore, do not merge the competition branch wholesale or flip its environment flags on `main`. First port the SUN path as a controlled, minimal integration against the current default branch and rerun the paired evaluation there.

## 3. What SUN is, architecturally

The source audit shows that SUN is not a replacement for the whole CPU-LLM graph and not a separate deductive engine.

- SUN's `logical_binding.bind_compiled` compiles richer prompt/source language and hands admitted rule groups to `evaluate_bound_groups`.
- Main's `condition_binding.bind_conditions` also reaches `evaluate_bound_groups`.
- The common evaluator invokes the registered deductive node and independently replays the proof.
- SUN's observed advantage is primarily semantic compilation, source/query interpretation, role/condition binding, and proof admission, not a new final deductive kernel.

The architecture should therefore treat SUN as the preferred semantic front end/compiler for its supported request class, while retaining the existing reasoning nodes and shared proof machinery.

## 4. Current default-path gap

The current `main` tree contains the original `condition_binding.py`, `reasoning_context.py`, `scenario_context.py`, and `pipeline.py`. It does not contain the competition branch's `logical_compiler.py` or `logical_binding.py` modules. The competition branch's SUN integration is flag-gated and staged; its end-to-end design explicitly describes the SUN receipt as shadow/diagnostic output, not a public answer replacement.

The documented eligible SUN request class is also narrower than all normal CPU-LLM requests. Standalone WH questions, compound/stateful requests, strict/time-scoped requests, specialist paths, and protected clarifications have restrictions or exclusions. A universal route to SUN would therefore be a behavior change without demonstrated coverage.

## 5. Proposed target routing

For an eligible evidence-based logical request:

1. Run existing authentication, tenant/source scope, raw-prompt guard, and clarification gates first.
2. Route the semantic request through SUN's compiler as the preferred interpretation and binding path.
3. Keep the original retrieval corpus, source snapshots, PrismResonance and VectorPrism retrieval, source hashes, and ACL checks authoritative.
4. Send only validated typed structures to existing reasoning nodes. Retain the shared deductive/nonmonotonic nodes and independent proof replay.
5. Keep causal, temporal, modal, spatial, analogical, compositional, probabilistic, argumentation, finance, math, and other specialists in their current ownership boundaries. SUN may nominate typed work but must not silently absorb or bypass them.
6. If SUN encounters unsupported language, ambiguity, conflict, missing evidence, budget exhaustion, or internal error, fail closed and hand back to the existing safe path or clarification behavior. Never convert unresolved into false.
7. Preserve existing final audit, evidence licensing, response realization, and delivery contracts. No direct answer promotion from a SUN receipt.

This makes SUN the default *semantic front door* for the eligible request class, not the default replacement for every node.

## 6. Required acceptance gates before default activation

### A. Rebase and current-main parity

- Port only the minimum SUN modules and adapters needed onto a new branch based on current `main`.
- Do not merge the 176-commit research branch wholesale.
- Run the exact 654-case suite against the ported implementation and the current Main baseline.
- Add a shared-kernel parity test with identical prevalidated premises and goals.

### B. Independent language validation

- Obtain independent review of the existing 40-case gold structures.
- Add a larger genuinely held-out natural-language suite with multiple annotators/adjudication.
- Include broad grammar, paraphrases, negation, quantifiers, identity/coreference, modality, temporal scope, exceptions, multi-clause sentences, ambiguous references, and adversarial distractors.
- Freeze test data before tuning. Do not tune against the held-out set.

### C. End-to-end application validation

- Run both routes on identical source snapshots, tenant/source scopes, retrieval candidates, and request budgets.
- Measure final answer correctness, proof soundness, proof completeness, abstention quality, evidence recall, and preservation of existing correct answers.
- Include protected paths: strict evidence, time/as-of, compounds, multi-turn/stateful, specialist requests, early clarification, and access-denied cases.
- Verify that source replacement/deletion, stale hashes, cross-tenant candidates, conflicting source versions, and prompt injection cannot leak into proof admission.

### D. Operational cost and reliability

- Measure p50/p95 latency, CPU time, memory, compiler/replay budgets, retrieval expansion, and error rates by request family.
- Require deterministic repeated runs where deterministic behavior is promised.
- Verify feature-flag-off behavior is byte/contract compatible with current `main`.
- Establish explicit rollback and fallback behavior.

### E. Promotion policy

Default activation is acceptable only if SUN improves end-to-end answerability without increasing false-positive proofs, weakening evidence/scope guarantees, or regressing protected paths. The current benchmark's zero false proofs is encouraging but not sufficient by itself.

## 7. Final recommendation

**The direction is supported; immediate universal default activation is not.**

Proceed with a minimal integration branch based on current `main`. The target should be SUN-first semantic compilation for the supported evidence-based reasoning class, with all other nodes retained and the existing verifier/finalization path unchanged. Keep shadow mode until current-main parity, independent held-out language validation, matched end-to-end evaluation, and resource tests pass. Then enable SUN by default for that eligible class, not for every request in CPU-LLM.

No production code or default routing is changed by this audit.

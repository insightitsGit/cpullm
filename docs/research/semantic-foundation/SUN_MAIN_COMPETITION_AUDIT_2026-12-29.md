# Main vs SUN competition audit — 2026-12-29

Status: first full three-cohort execution completed: 654 paired cases across three cohorts. Both production implementations remained frozen. The competition evaluates Main's existing semantic path against SUN's existing logical compiler and proof-admission path. Frontier is excluded.

## 1. Execution provenance

- Repository: `insightitsGit/cpullm`
- Branch: `research/sun-reasoning-evaluation`
- Successful final run: [GitHub Actions run #24](https://github.com/insightitsGit/cpullm/actions/runs/52538713011)
- Run commit: `48f66c3c2d5c4448a7712f426c5a06afcb4b1af0`
- Artifact: [sun-main-competition-v1](https://github.com/insightitsGit/cpullm/actions/runs/52538713011/artifacts/18150369701)
- Existing SUN regression controls: 75 passed, 659 subtests passed.
- Competition runner: completed successfully; 0 critical failures.
- Each arm was run twice per case. All repeats were deterministic.
- No false-positive proofs or evidence-integrity failures were recorded.

The first 600-case run exposed an annotation mistake: 76 SUN conditional conclusions were initially labeled as abstentions. The gold labels for `if_unknown` and `and_missing` were reviewed and corrected to `conditional`. No system code was changed. The correction is documented in [ANNOTATION_AUDIT.md](../../../benchmarks/sun-main-v1/ANNOTATION_AUDIT.md).

## 2. Controlled ground-logic cohort

600 cases: 20 relation families × 2 synthetic domains × 15 patterns. It covers direct and negative facts, conditional rules, missing and contradicted antecedents, conjunction, only-if direction, unless exceptions, multi-rule chains, and contradictions.

| Metric | B0 direct-match | Main (M) | SUN (S) |
|---|---:|---:|---:|
| Exact decision accuracy | 36.7% | 87.3% | **100.0%** |
| Coverage on 380 decidable cases | 0.0% | 80.0% | **100.0%** |
| Proof soundness | n/a | 100.0% | 100.0% |
| Proof completeness | 0.0% | 80.0% | **100.0%** |
| False-positive proofs | 0 | 0 | 0 |
| Correct abstentions | 220/220 | 220/220 | 220/220 |
| Repeat mismatches | 0 | 0 | 0 |

Main handled 304 of the 380 answerable cases and abstained correctly on all 220 gold-abstention cases. Its 76 misses were conditional outcomes in the `if_unknown` and `and_missing` patterns. SUN handled all 380 answerable cases, including all 76 conditional outcomes, and abstained correctly on all 220 abstention cases.

## 3. Natural-language diagnostic cohort

14 mechanism-focused diagnostic cases. This is a small diagnostic set, not a held-out or representative generalization benchmark.

| Metric | B0 direct-match | Main (M) | SUN (S) |
|---|---:|---:|---:|
| Exact decision accuracy | 50.0% | 50.0% | **92.9%** |
| Coverage on 7 decidable cases | 0.0% | 0.0% | **85.7%** |
| Proof soundness | n/a | n/a | 100.0% |
| Proof completeness | 0.0% | 0.0% | **85.7%** |
| False-positive proofs | 0 | 0 | 0 |
| Correct abstentions | 7/7 | 7/7 | 7/7 |
| Repeat mismatches | 0 | 0 | 0 |

SUN produced six correct verified proofs and abstained correctly on all seven cases where abstention was expected. Its one miss was a positive named-identity case involving “my friend Annita”; with the configured spaCy parser, it returned `unresolved_language`. The near-miss spelling variant was correctly rejected. Main abstained on all seven answerable diagnostic cases.

## 4. Frozen natural-language challenge cohort

40 manually authored challenge cases were frozen before this execution. They cover permission, conditional prerequisites, negative permission, exceptions, quantifiers, identity, passive/active role direction, temporal modifiers, contradictions, and modality. The cases are not externally independently annotated and are not statistically representative; treat them as a challenge set rather than a broad generalization estimate.

| Metric | B0 direct-match | Main (M) | SUN (S) |
|---|---:|---:|---:|
| Exact decision accuracy | 35.0% | 35.0% | **82.5%** |
| Coverage on 26 decidable cases | 0.0% | 0.0% | **73.1%** |
| Proof soundness | n/a | n/a | **100.0%** |
| Proof completeness | 0.0% | 0.0% | **73.1%** |
| False-positive proofs | 0 | 0 | 0 |
| Correct abstentions | 14/14 | 14/14 | 14/14 |
| Repeat mismatches | 0 | 0 | 0 |

SUN produced 19 correct verified proofs out of 26 answerable cases and abstained on all 14 cases where abstention was expected. The seven misses were:
- three dispatcher/route/cargo cases rejected as `unresolved_source_language`;
- one conditional appeal case where an irrelevant but unsupported scenario sentence caused `unresolved_language`;
- two named-witness cases involving “my colleague Neda” rejected as `unresolved_language` (the positive case and the case with an additional compatible customer role);
- one future-eligibility case rejected as `unresolved` despite enabling the documented modal-binding flag.

Main and B0 abstained on all 26 answerable challenge cases. SUN's misses were safe abstentions, not false proofs. The named-witness and future-modality results are useful targets for future evaluation, but SUN remains frozen for this benchmark.

## 5. What the comparison says

**SUN is the stronger system on the tested cohorts.** It consistently admits and verifies more of the evaluated logical tasks than Main, particularly conditional conclusions, permission structures, quantifier-bearing rules, and role-aware language.

This does not show that SUN contains a separate or inherently stronger deductive inference engine. Main's `condition_binding.bind_conditions` and SUN's `logical_binding.bind_compiled` both call the shared `evaluate_bound_groups` routine and the same registered deductive node. The measured incremental advantage is primarily SUN's richer semantic compilation, source/query interpretation, and proof-admission path.

The formal-premise comparison is therefore a shared-kernel parity control, not a separate Main-versus-SUN contest. See [SUN_MAIN_FORMAL_PREMISE_KERNEL_AUDIT_2026-12-29.md](SUN_MAIN_FORMAL_PREMISE_KERNEL_AUDIT_2026-12-29.md).

## 6. Safety and implementation freeze

A GitHub compare against the evaluation base commit showed that the branch changes are confined to the evaluation workflow, benchmark runner/data/docs, and research specifications/reports. No files under `src/cpu_llm/` or production/runtime paths were changed. Frontier was neither called nor modified. No production index writes or answer promotions occurred.

## 7. Decision and remaining work

Provisional decision: **retain SUN as a distinct semantic compilation and reasoning-admission specialist.** The current evidence supports using SUN to expand the range of language and logical structures Main can safely admit, while retaining the shared proof verifier. It does not justify replacing Main or claiming that SUN is generally superior across all reasoning domains.

Remaining work before a production architecture decision:
1. Independent external review of challenge gold structures and a larger, genuinely held-out natural-language benchmark.
2. A matched end-to-end application cohort using identical evidence snapshots, retrieval settings, and tenant/source scopes.
3. Per-family latency, memory, CPU-cost, and resource comparisons.
4. Deeper diagnosis of named-identity, dispatcher/route, irrelevant-clause, and future-modality abstentions.
5. A shared formal-premise parity test for the common deductive kernel.

Do not tune SUN against the frozen challenge set. Any implementation change requires a new benchmark version and a separate before/after comparison.

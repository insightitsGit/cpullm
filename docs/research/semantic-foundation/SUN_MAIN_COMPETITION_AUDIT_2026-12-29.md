# Main vs SUN competition audit — 2026-12-29

Status: first paired execution completed. The implementation is frozen. This report covers the 600-case controlled cohort and the 14-case natural-language diagnostic cohort only.

## 1. Execution provenance

- Repository: `insightitsGit/cpullm`
- Branch: `research/sun-reasoning-evaluation`
- Successful run: [GitHub Actions run #9](https://github.com/insightitsGit/cpullm/actions/runs/52537756617)
- Run commit: `3e1b4abc3bc4948229a12948c2bec62796ed35d0`
- Artifact: [sun-main-competition-v1](https://github.com/insightitsGit/cpullm/actions/runs/52537756617/artifacts/18150708059)
- Existing SUN controls: 75 passed, 659 subtests passed.
- Competition runner: completed successfully; 0 critical failures.
- Each arm was run twice per case. All repeats were deterministic.
- No false-positive proofs or evidence-integrity failures were recorded.

The earlier initial run is not the final result. It exposed a gold-label mistake: 76 SUN conditional conclusions were initially labeled as abstentions. The reviewed labels for `if_unknown` and `and_missing` were corrected to `conditional`. No SUN or Main source code was changed. See [ANNOTATION_AUDIT.md](../../../benchmarks/sun-main-v1/ANNOTATION_AUDIT.md).

## 2. Controlled ground-logic cohort

600 cases: 20 relation families × 2 synthetic domains × 15 patterns. The cohort covers direct and negative facts, conditional rules, missing and contradicted antecedents, conjunction, only-if direction, unless exceptions, multi-rule chains, and contradictions.

| Metric | B0 direct-match | Main (M) | SUN (S) |
|---|---:|---:|---:|
| Exact decision accuracy | 36.7% | 87.3% | **100.0%** |
| Coverage on 380 decidable cases | 0.0% | 80.0% | **100.0%** |
| Proof soundness | n/a | 100.0% | 100.0% |
| Proof completeness | 0.0% | 80.0% | **100.0%** |
| False-positive proofs | 0 | 0 | 0 |
| Correct abstentions | 220/220 | 220/220 | 220/220 |
| Repeat mismatches | 0 | 0 | 0 |

Interpretation:
- Main correctly handled the 304 cases for which it returned a definite or supported result, and correctly abstained on all 220 gold-abstention cases.
- Main missed 76 valid conditional outcomes. These were the 38 `if_unknown` and 38 `and_missing` cases.
- SUN correctly handled all 380 answerable cases, including all 76 conditional outcomes, and abstained on all 220 cases where the benchmark expected abstention.
- B0 is intentionally limited to direct matches; it correctly abstained on all 220 unanswerable cases but did not solve the reasoning cases.

## 3. Natural-language diagnostic cohort

14 manually reviewed diagnostic cases. This is a small diagnostic set, not a held-out or representative generalization benchmark.

| Metric | B0 direct-match | Main (M) | SUN (S) |
|---|---:|---:|---:|
| Exact decision accuracy | 50.0% | 50.0% | **92.9%** |
| Coverage on 7 decidable cases | 0.0% | 0.0% | **85.7%** |
| Proof soundness | n/a | n/a | 100.0% |
| Proof completeness | 0.0% | 0.0% | **85.7%** |
| False-positive proofs | 0 | 0 | 0 |
| Correct abstentions | 7/7 | 7/7 | 7/7 |
| Repeat mismatches | 0 | 0 | 0 |

SUN produced six correct verified proofs and correctly abstained on all seven cases where the expected outcome was abstention. Its one miss was the positive named-identity case involving “my friend Annita”; with the configured spaCy parser, SUN returned `unresolved_language` instead of proving eligibility. The near-miss spelling variant was correctly rejected. This is a coverage limitation, not a false proof.

Main abstained on all seven answerable natural-language cases. It correctly abstained on the seven negative, conflicting, ambiguous, or unsupported cases.

## 4. What the comparison says

**On these two cohorts, SUN is the stronger system.** The clearest measured advantage is semantic compilation and admission of more expressive source/query structures, especially conditional outcomes, permissions, quantifier-bearing rules, and role-aware language.

This does not show that SUN contains a wholly separate or superior inference engine. Main's `condition_binding` path and SUN's `logical_binding` path both use the shared `evaluate_bound_groups` verification routine and the registered deductive reasoning node. The evidence suggests SUN's incremental advantage is primarily in translating and admitting richer language into verified logical structures, while the proof machinery is shared.

The natural-language result is promising but limited: 14 cases are too few to establish general language competence. The named-identity miss also shows that parser-enabled behavior needs additional scrutiny.

## 5. Safety and implementation freeze

A GitHub compare against the benchmark base commit showed only six changed files:
- evaluation workflow;
- benchmark runner, manifest, README, and annotation audit;
- evaluation specification.

No files under `src/cpu_llm/` or production/runtime paths were changed. Frontier was not called or modified. The benchmark made no production index writes or answer promotions.

## 6. Decision and next stages

Provisional decision: **retain SUN as a distinct semantic compilation and reasoning-admission specialist for further evaluation.** Do not yet claim that SUN is generally better at all reasoning or that it should replace Main.

Before making an architecture decision, complete:
1. A larger, independently authored, held-out natural-language benchmark with independently reviewed gold structures.
2. A formal-premise cohort to isolate the shared deductive kernel from language interpretation.
3. A matched end-to-end application cohort using identical evidence snapshots, retrieval settings, and source/tenant scopes.
4. A parser configuration comparison, including the named-identity failure observed here.
5. Latency, memory, and CPU-cost comparisons alongside accuracy and abstention.

Do not tune SUN against the held-out set. Any later implementation changes require a new versioned benchmark and a separate before/after comparison.

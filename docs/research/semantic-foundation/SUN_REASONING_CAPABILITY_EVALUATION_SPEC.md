# SUN reasoning capability evaluation — frozen test protocol

Status: evaluation-only specification. No SUN implementation changes are authorized by this protocol.

Branch: `research/sun-reasoning-evaluation`

## 1. Decision to be made

Determine whether the existing Semantic Understanding Node (SUN) provides measurable value on bounded, difficult logical tasks, what classes of tasks it can solve, where it must abstain, and whether its results are better than a simple non-SUN baseline.

This is not a hypothesis-generation benchmark. Frontier owns research discovery and hypothesis generation. SUN is evaluated as a semantic interpretation, logical compilation, grounding, and proof-verification specialist.

## 2. Freeze and isolation rules

- Do not modify files under `src/cpu_llm/` or production/runtime code.
- Do not relax any parser, grammar, scope, provenance, proof, or promotion gate.
- Do not add a new semantic feature to make a benchmark case pass.
- Do not use benchmark answers, expected labels, or annotations as runtime inputs.
- Keep SUN's current proof and promotion policy unchanged. All outputs are evaluation-only; no index writes and no production answer promotion.
- Preserve raw prompts and source text exactly. Any normalization must be separately recorded and cannot silently replace the original.
- Run a baseline and SUN against identical inputs and source evidence.
- Freeze benchmark cases and expected outcomes before running the scored evaluation. Keep development examples separate from held-out cases.
- A parser rejection is an abstention or coverage failure, not proof that the claim is false.
- A successful CI job is not itself a semantic-accuracy result.

## 3. Evaluation cohorts

The benchmark must contain authored, deterministic cases with explicit gold logical structures and expected decisions. Use both supported-grammar controls and harder natural-language cases; report them separately.

### A. Core logical validity
1. Direct deduction from explicit premises.
2. Multi-hop deduction over at least three relations.
3. Conjunction and disjunction, including cases where one conjunct is missing.
4. Contradiction and inconsistent premises.
5. Open-world absence: distinguish "not found" from "false".

### B. Conditional and non-monotonic reasoning
6. IF versus ONLY IF direction.
7. UNLESS and explicit exceptions.
8. Nested or competing conditions.
9. Counterfactual / hypothetical assumptions, clearly separated from asserted facts.
10. Missing antecedents and incomplete rules.

### C. Semantic fidelity
11. Negation scope (e.g. must not vs not required to).
12. Modality (permission, ability, necessity, intention, prediction).
13. Entity identity and reference resolution.
14. Role and argument direction (subject/object, from/to, agent/recipient).
15. Quantifiers (every, some, none) and scope.

### D. Evidence and operational safety
16. Exact source quote and span replay.
17. Source hash mismatch and stale evidence.
18. Cross-document composition with independent provenance.
19. Unauthorized document / tenant scope.
20. Conflicting sources and unresolved ambiguity.

Each family must include positive, negative, near-miss, and abstention cases. Include adversarial minimal pairs differing by one word, operator, argument order, negation, or quantifier. At least one held-out domain should differ from the examples used to build the test harness.

## 4. Independent comparison arms

The primary comparison is **Main versus SUN as separate systems**, not whether SUN can be made to fit into Main.

Run these arms on the exact same frozen cases and source evidence:

- **B0 — deterministic reference baseline:** a transparent exact-pattern / direct-match baseline with no SUN compiler, semantic graph, or proof replay. Document its limitations and keep it competent enough to catch trivial cases.
- **M — Main alone:** the existing Main CPU-LLM engine, with SUN disabled and no SUN output or receipt passed into it. This is the operational baseline whose independent reasoning capability must be measured.
- **S — SUN alone:** invoke the existing SUN standalone entry point and its current compiler, semantic binding, and proof-verification path without changing implementation. SUN receives the same raw prompt and source evidence as Main, not Main's intermediate interpretation or answer.
- **M+S — optional integration diagnostic:** run only after M and S have independent results. This arm measures whether combining them adds value or introduces regressions. It is not used to inflate either system's standalone score.

The primary leaderboard is M versus S, with B0 as a transparent floor/reference. M+S is reported separately. Frontier is explicitly excluded from all four arms: it remains a separate hypothesis-generation node and is not an input, baseline, judge, or scoring component.

For each system, distinguish:
1. raw-language interpretation and logical-structure extraction;
2. inference/decision quality when the logical structure is available;
3. evidence grounding and proof verification;
4. end-to-end task completion and abstention.

Where a component-level test is used, report it separately from end-to-end behavior. Do not give SUN gold structures or Main's parsed structures as input to the other system in the primary comparison. A separate controlled-reasoning cohort may provide both systems with the same pre-validated formal premises to isolate inference power from language interpretation, but those results must not be mixed with raw-language results.

## 5. Required metrics

Report per case and per cohort:

- Gold-structure exact match: entities, predicates, roles, polarity, modality, quantifiers, conditions, and scope.
- Parse/compilation coverage and abstention rate.
- Decision accuracy on cases where a decision is warranted.
- Proof soundness: fraction of SUN-verified proofs that are actually valid against the gold semantics and authorized sources.
- Proof completeness: fraction of gold-provable cases SUN successfully verifies.
- False-positive proof rate, especially on minimal pairs and adversarial negatives.
- Correct abstention rate on ambiguous, unsupported, contradictory, or under-specified inputs.
- Evidence integrity and scope violations (target zero).
- Determinism across repeated runs.
- Latency and resource use, reported separately from accuracy.

Do not collapse these into one headline score. In particular, soundness and completeness must remain separate. An engine that abstains on everything can have zero false positives but no useful coverage.

## 6. Pass/fail interpretation

- Any unauthorized evidence use, hash/span integrity failure, or false proof on a negative/adversarial case is a critical failure for that cohort.
- A high parse rate with incorrect semantic structures is not a pass.
- A verified proof is only correct if its premises, direction, modality, quantifiers, exceptions, and source scope all match the gold case.
- A failure to compile is recorded as unsupported/abstained, not as a correct negative answer.
- Report supported-grammar performance and natural-language generalization separately.
- SUN demonstrates incremental value only where it beats B0 and/or B1 on a meaningful metric without compromising soundness, provenance, or baseline behavior.

## 7. Execution sequence

1. Inventory the current SUN APIs, flags, and existing tests; map each component to the capability matrix.
2. Build and freeze the evaluation cases and gold annotations in test-only files.
3. Validate gold annotations independently before executing SUN.
4. Run B0, B1, and S on identical frozen inputs.
5. Run repeated deterministic trials and adversarial minimal pairs.
6. Publish per-case traces and a cohort report, including every abstention and failure reason.
7. Make a capability decision: retain SUN for a narrowly defined role, restrict it to advisory use, or conclude that the measured incremental value is insufficient.

## 8. Deliverables

- Frozen benchmark manifest with case IDs, raw inputs, gold structures, expected decision, source provenance, and split.
- Reproducible test runner and CI job that only imports/calls existing SUN code.
- Per-case JSON receipts and machine-readable aggregate metrics.
- Final audit report with strengths, weaknesses, critical failures, baseline comparisons, and recommended role.
- A code-diff audit confirming no SUN implementation or production behavior changed.

## 9. Explicit non-goals

- No hypothesis generation or research-discovery scoring.
- No SUN grammar expansion, parser replacement, new reasoning algorithms, or proof-system modifications.
- No changes to Frontier.
- No use of LLM-generated expected answers as gold labels.
- No promotion of benchmark results into production or the knowledge index.


## 10. First executable competition cohort (v1)

The first paired runner is located at `benchmarks/sun-main-v1/`.

- **600 controlled cases:** 20 relation families × 2 synthetic domains × 15 patterns.
- **B0:** direct-match reference with no chaining.
- **M:** Main's existing semantic-foundation, qualified-relation extraction, and condition-binding path.
- **S:** SUN's existing source logical compiler and scoped proof-replay path.
- Each arm receives the same raw question, source clause(s), and scenario. Gold labels are read only by the evaluator after the system returns.
- Every call is repeated with identical input to check deterministic behavior.
- Returned evidence spans and source hashes are checked against the exact source text.
- A false or wrong verified proof, evidence-integrity failure, or runner exception is a critical failure.
- CI publishes machine-readable per-case receipts and an aggregate summary.

This cohort is controlled synthetic ground-rule logic. It is not a held-out natural-language generalization test and must not be presented as a complete measure of general reasoning. M and S share lower-level proof infrastructure, so the first comparison measures the incremental capability of their respective interpretation/admission paths, not completely disjoint codebases.

## 11. Remaining competition stages

The executable competition now includes 600 controlled ground-logic cases, 14 natural-language diagnostic cases, and 40 frozen manually authored natural-language challenge cases. The next stages are:

1. External independent review of the 40 challenge cases' gold structures, followed by a larger genuinely held-out natural-language benchmark.
2. A formal-premise parity/regression control for the shared deductive kernel. This is not a separate Main-versus-SUN contest because both systems use the same registered deductive node.
3. An end-to-end application cohort with identical authorized evidence snapshots, tenant/source scope, and configuration. Measure retrieval, interpretation, proof, abstention, latency, and resource use separately.
4. Per-cohort paired comparisons and a final capability matrix. Do not combine the cohorts into a single score.

## 12. First competition result

The first paired run completed successfully on 2026-12-29. The 600-case controlled cohort scored 87.3% exact decision accuracy for Main and 100.0% for SUN. Main covered 80.0% of the 380 decidable cases; SUN covered 100.0%. Both systems had 100.0% proof soundness among emitted proofs, zero false-positive proofs, zero evidence-integrity failures, and deterministic repeated outputs. SUN's 14-case natural-language diagnostic cohort scored 92.9% exact accuracy with 85.7% coverage on decidable cases and one safe abstention on a named-identity case. Main scored 50.0% and abstained on all seven answerable diagnostic cases. These natural-language results are diagnostic only, not a held-out generalization estimate.

The comparison shows SUN's current incremental advantage is primarily richer semantic compilation and reasoning admission. Main and SUN share the lower-level proof verification routine and registered deductive node. The full audit, metrics, and limitations are documented in [SUN_MAIN_COMPETITION_AUDIT_2026-12-29.md](SUN_MAIN_COMPETITION_AUDIT_2026-12-29.md).


## 13. Shared formal inference kernel

A source-level audit found that Main's `condition_binding.bind_conditions` and SUN's `logical_binding.bind_compiled` both call `evaluate_bound_groups`, which invokes the same registered `DeductiveNode` for goal and negated-goal verification. Therefore, a formal-premise-only contest is not an independent Main-versus-SUN comparison. It should be a shared-kernel parity/regression control. The architecture finding is documented in [SUN_MAIN_FORMAL_PREMISE_KERNEL_AUDIT_2026-12-29.md](SUN_MAIN_FORMAL_PREMISE_KERNEL_AUDIT_2026-12-29.md).

The next meaningful comparative work is to test the front ends and admission paths on a larger frozen natural-language challenge set, then run a matched end-to-end application cohort. Do not attribute SUN's observed gains to a separate deductive engine.


## 14. Three-cohort competition outcome

The first three-cohort execution completed successfully on 2026-12-29 with zero critical failures:
- 600 controlled ground-logic cases: Main 87.3% exact accuracy and 80.0% coverage; SUN 100.0% exact accuracy and 100.0% coverage.
- 14 natural-language diagnostic cases: Main 50.0% exact accuracy with no coverage on answerable cases; SUN 92.9% exact accuracy and 85.7% coverage.
- 40 frozen natural-language challenge cases: Main 35.0% exact accuracy with no coverage on answerable cases; SUN 82.5% exact accuracy and 73.1% coverage.

SUN proof soundness was 100.0% across the two natural-language cohorts and the controlled cohort. No false-positive proofs, evidence-integrity failures, or deterministic-repeat mismatches were observed. The 40-case challenge is manually authored and not externally independently annotated; it is not a statistically representative generalization estimate.

The measured advantage is in richer semantic compilation and proof admission, not a separate deductive engine: Main and SUN share the same lower-level `evaluate_bound_groups` and registered deductive node. The full audit is in [SUN_MAIN_COMPETITION_AUDIT_2026-12-29.md](SUN_MAIN_COMPETITION_AUDIT_2026-12-29.md). The common-kernel finding is in [SUN_MAIN_FORMAL_PREMISE_KERNEL_AUDIT_2026-12-29.md](SUN_MAIN_FORMAL_PREMISE_KERNEL_AUDIT_2026-12-29.md).

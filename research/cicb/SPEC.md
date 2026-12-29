# CPU-LLM Incremental Contribution Benchmark (CICB)

**Status:** Research specification / v0.1  
**Branch:** `research/cpulm-incremental-contribution-benchmark`  
**Repository:** `insightitsGit/cpullm`  
**Date:** 2026-12-29

## 1. Purpose

This project will determine, with reproducible evidence, whether and where CPU-LLM contributes incremental value to LLM-assisted research discovery.

The central question is:

> Could an LLM, given the same literature corpus and a fair opportunity to reason over it, generate the same research leads, hypotheses, and articles without CPU-LLM?

We cannot answer this by inspecting polished articles alone. Final prose does not reveal which system found a source, noticed a contradiction, composed a relation, proposed a hypothesis, or merely helped write the explanation. We need counterfactual experiments and a provenance audit.

The goal is not to prove CPU-LLM is necessary. The goal is to measure its contribution, including cases where it contributes nothing or makes the workflow worse.

## 2. Research questions

### Primary question

Does the structured, CPU-based relational evidence engine provide measurable incremental value to LLM-assisted scientific discovery beyond what an LLM can achieve using the same literature corpus and conventional retrieval?

### Secondary questions

1. Which stages benefit from CPU-LLM: corpus coverage, evidence extraction, relation composition, contradiction detection, hypothesis generation, experiment design, or verification?
2. Does CPU-LLM improve the quality of research leads, or does it mainly improve traceability and evidence organization?
3. Can the observed benefit be reproduced on topics and documents not used to develop the existing research articles?
4. What is the contribution of the LLM, CPU-LLM, human researcher, and their interaction in each existing case?
5. What are the compute, latency, and cost trade-offs of any measured quality improvement?

## 3. Scope and non-goals

### In scope

- Retrospective provenance audit of the existing research cases in `experiments/`.
- Controlled ablation experiments comparing LLM-only, conventional RAG + LLM, CPU-LLM-only, and CPU-LLM + LLM workflows.
- Prospective, blinded evaluation on held-out research topics.
- Stage-level and end-to-end evaluation.
- Reproducible datasets, prompts, configurations, outputs, scoring rubrics, and run metadata.

### Out of scope

- Proving that every existing article is a novel scientific discovery.
- Treating publication-ready prose as evidence that the underlying hypothesis is novel or correct.
- Replacing the existing CPU-LLM engine or changing its production behavior as part of this benchmark.
- Using benchmark results to make clinical, financial, or other high-stakes recommendations.
- Claiming historical provenance when logs or source artifacts do not exist.

## 4. Definitions

- **Research lead:** A potentially useful observation, tension, gap, relationship, or question grounded in one or more sources.
- **Hypothesis:** A specific, falsifiable proposed explanation or prediction.
- **Evidence coverage:** The extent to which relevant source evidence is found and represented.
- **Relation composition:** Combining explicit relations or facts across sources into a traceable higher-order relation.
- **Incremental contribution:** A measurable improvement attributable to adding CPU-LLM under otherwise controlled conditions.
- **Historical provenance:** Contemporaneous records showing what a component produced and when.
- **Retrospective attribution:** An inference about component contribution made after the work was completed. It must not be presented as historical proof.
- **Novelty:** A claim that is not already established in the relevant prior literature, assessed against a documented search protocol. Novelty is not equivalent to correctness or usefulness.

## 5. System arms and counterfactual design

Every arm must receive the same frozen source corpus for a given case. Model identity, model version, system prompts, token budgets, retrieval limits, time limits, and other relevant settings must be recorded and held constant wherever possible.

| Arm | Configuration | Purpose |
|---|---|---|
| A: LLM-only | LLM receives the frozen corpus or the same permitted source material, with no CPU-LLM outputs, graph, relation index, or CPU-LLM-derived summaries. | Measures what the LLM can do without CPU-LLM. |
| B: CPU-LLM-only | CPU-LLM performs the supported deterministic extraction, relation, evidence, and screening operations. No LLM-generated hypothesis or prose is allowed in this arm. | Measures what the CPU-LLM components contribute independently. |
| C: Conventional RAG + LLM | Conventional retrieval supplies source passages to the same LLM, without CPU-LLM relational composition or CPU-LLM-derived structure. | Separates CPU-LLM's structured reasoning value from ordinary retrieval improvements. |
| D: CPU-LLM + LLM | The intended hybrid workflow, with CPU-LLM outputs made available to the LLM. | Measures the combined system and interaction effects. |

### Fairness requirements

1. Freeze and hash each corpus snapshot before running an experiment.
2. Prevent leakage of the target article, final hypothesis, or later experiment results into any arm.
3. Give arms equivalent access to the underlying literature. Record any unavoidable differences.
4. Match the LLM, model version, prompt budget, and inference settings across A, C, and D.
5. Record all LLM calls made inside CPU-LLM. If a supposedly CPU-only stage uses an LLM, it is not CPU-only and must be relabeled or isolated.
6. Match or report compute, wall-clock time, retrieval count, and token budgets. Report both budget-matched and unconstrained results when useful.
7. Do not manually improve an arm's output before primary scoring. Human editing is a separate, logged stage.
8. Run repeated trials where stochasticity applies. Preserve seeds and raw outputs.
9. Use the same evaluation rubric and blinded reviewers across arms.

A, C, and D are the essential counterfactual comparisons. B is a component-capability diagnostic, not necessarily a competing end-to-end article-generation system.

## 6. Attribution model

For each research case, build a provenance ledger with separate records for:

- Corpus and source acquisition.
- Relevant source passages and evidence extraction.
- Relations or contradictions identified.
- Research lead formulation.
- Hypothesis formulation.
- Experiment design and implementation.
- Analysis and interpretation.
- Article drafting and revision.
- Human decisions, corrections, and rejected alternatives.

Each record should include, where available:

- Stable case and artifact IDs.
- Timestamp and actor/component.
- Input artifact hashes.
- Exact prompt, configuration, and model/version.
- Raw output or commit/file reference.
- Whether the item was accepted, rejected, or modified.
- A link to the next artifact in the chain.

Assign contribution labels only when supported: `CPU-LLM`, `LLM`, `Human`, `Joint`, or `Unknown`.

Use confidence labels: `Verified` (contemporaneous logs/artifacts), `Partially verified` (incomplete chain), `Retrospective` (inferred after the event), or `Unknown` (insufficient evidence).

Do not force a single owner when the contribution was collaborative. A system may surface a contradiction while a human formulates the question and an LLM drafts the hypothesis.

## 7. Evaluation framework

Evaluation must be performed at both intermediate stages and end-to-end.

### Primary outcome

**Blinded research-lead quality score**, using a preregistered rubric. Reviewers should score outputs without knowing which arm produced them.

The rubric should assess:

1. Evidence grounding and source traceability.
2. Relevance to the research question.
3. Specificity and falsifiability.
4. Whether the lead captures a meaningful tension, gap, or relationship.
5. Novelty relative to the documented literature search.
6. Experimental testability and usefulness.
7. Calibration: whether uncertainty and limitations are stated accurately.

Use anchored scoring levels with written examples. Do not rely on an unstructured “which answer sounds better?” judgment.

### Secondary metrics

- Relevant evidence recall and precision.
- Citation correctness and support rate.
- Relation extraction precision/recall on an annotated subset.
- Contradiction detection precision/recall.
- Novel-hypothesis precision and recall, where a defensible reference set exists.
- Number of independently useful leads per fixed compute/time budget.
- Experiment-design score.
- Reviewer agreement.
- Latency, token use, CPU/GPU use, and estimated cost.
- Failure rate, unsupported claims, and false-positive lead rate.

Novelty judgments require a defined search date, databases, query strategy, inclusion criteria, and reviewer protocol. A novelty score must not be inferred solely from the absence of a match in the supplied corpus.

### Main comparisons

Let Q(X) be the preregistered quality score for system arm X.

- CPU-LLM incremental value over LLM-only: `Δ_CPU = Q(D) - Q(A)`
- Value over conventional retrieval: `Δ_structured = Q(D) - Q(C)`
- CPU-LLM standalone capability: `Q(B)`, interpreted as a component diagnostic.
- Hybrid interaction: estimate whether the combined system improves beyond the separately measured contributions of the components, using a predefined factorial analysis where the design supports it.

Report effect sizes, uncertainty intervals, sample sizes, and per-case results. Do not report only an aggregate average.

## 8. Dataset and case selection

### Retrospective set

Start with the existing research cases under `experiments/` (currently inventoried as 17 cases in the recent branch audit). Reconfirm the inventory against the selected commit before implementation. Do not assume all cases have equivalent artifacts or provenance.

For each case, collect the full article and experiment README, source corpus or source list and available snapshots, CPU-LLM outputs and logs, LLM prompts and responses, relevant code/configurations/experiment outputs, commit history and timestamps, human edits and decisions, and prior-art search notes and novelty-gate decisions.

Missing records must be marked missing. The retrospective set can reveal plausible contribution patterns, but incomplete records cannot establish a counterfactual.

Include negative and ambiguous cases. Preserve cases where the system returned no hypothesis, failed a coverage gate, produced only thin grounding, or surfaced a broad tension that a human later sharpened. These are important evidence, not inconvenient exceptions.

### Prospective held-out set

Create a separate set of research topics and literature snapshots that were not used to develop the existing articles or benchmark prompts. Keep target answers and later literature hidden from the systems during generation.

Select topics across multiple domains and difficulty levels. Define inclusion criteria before running the systems. Avoid selecting only topics expected to favor CPU-LLM.

## 9. Experimental protocol

1. **Freeze:** Select a commit, corpus snapshots, article versions, and benchmark configuration. Hash all inputs.
2. **Inventory:** Create a case manifest and provenance-completeness assessment.
3. **Annotate:** Prepare source evidence and reference annotations for a subset. Use independent annotators where possible.
4. **Preregister:** Freeze hypotheses, primary metric, rubric, exclusions, sample sizes, analysis, and stopping rules before prospective runs.
5. **Run:** Execute A, B, C, and D with logged settings and raw outputs.
6. **Blind:** Remove system identifiers and randomize output order for reviewers.
7. **Score:** Use at least two independent reviewers for the primary outcome when feasible; adjudicate disagreements using a documented procedure.
8. **Analyze:** Report per-case and aggregate results, uncertainty, costs, and failure modes.
9. **Replicate:** Repeat a subset with a second model or independent corpus snapshot to test robustness.
10. **Publish:** Preserve all reproducibility artifacts and document limitations, including null results.

## 10. Threats to validity

- **Historical leakage:** Existing articles or conclusions may have entered the corpus or prompts. Prevent this with time-bounded corpus snapshots.
- **Unequal information access:** Arms may receive different evidence. Log and control retrieval access.
- **Model confounding:** Different LLM versions or prompts can dominate observed differences. Pin versions and configurations.
- **Human contamination:** Human edits can erase the distinction between arms. Score raw outputs before editing.
- **Novelty hindsight:** Later literature can change novelty judgments. Record the search date and reassess separately.
- **Selection bias:** Only successful articles may have been preserved. Include failed and null cases where available.
- **Metric gaming:** Optimizing a single metric may reward verbose or speculative outputs. Use a multi-dimensional rubric and report unsupported claims.
- **Attribution overreach:** A system may have contributed to one stage without originating the final hypothesis. Preserve stage-level attribution.
- **Benchmark overfitting:** Repeated use of the 17 retrospective cases can tune the system to those topics. Keep prospective topics held out.

## 11. Deliverables

### Phase 1: Audit and reconstruction

- `case_manifest.json`: case IDs, artifacts, versions, hashes, and availability.
- `provenance_ledger.csv` or JSONL: stage-level contribution records.
- `provenance_assessment.md`: verified, partial, retrospective, and unknown attribution.
- `corpus_manifest.json`: corpus snapshots and source metadata.
- `missing_artifacts.md`: explicit list of unavailable evidence.

### Phase 2: Benchmark implementation

- Versioned arm configurations and prompts.
- Reproducible runner and result schema.
- Frozen scoring rubric and annotation guide.
- Raw outputs and run metadata.
- Automated integrity checks for corpus hashes, model settings, and output completeness.

### Phase 3: Evaluation and reporting

- Per-case comparison report.
- Aggregate statistical report.
- Failure analysis and examples.
- Cost/latency comparison.
- Final conclusion stating where CPU-LLM helps, does not help, or remains unproven.

## 12. Proposed repository layout

```text
research/cicb/
  README.md
  SPEC.md
  manifests/
    case_manifest.schema.json
    corpus_manifest.schema.json
    run_manifest.schema.json
  protocol/
    preregistration.md
    scoring_rubric.md
    annotation_guide.md
  data/
    README.md
  provenance/
    README.md
    ledger.schema.json
  configs/
    arm_a_llm_only.yaml
    arm_b_cpu_only.yaml
    arm_c_rag_llm.yaml
    arm_d_cpu_llm.yaml
  runners/
    README.md
  results/
    README.md
  reports/
    README.md
```

Do not commit private, licensed, or restricted source documents unless repository policy and source licenses explicitly permit it. Manifests may store identifiers, hashes, bibliographic metadata, and authorized locations instead.

## 13. Acceptance criteria

The benchmark is not considered complete until:

- Every included case has a manifest and an explicit provenance-completeness status.
- The four arms are defined precisely enough for another researcher to reproduce.
- LLM calls inside CPU-LLM are identified and accounted for.
- Corpus and configuration leakage checks pass.
- The primary rubric and analysis plan are frozen before prospective evaluation.
- Raw outputs and run metadata are preserved.
- Blinded scoring is completed with reviewer agreement reported.
- Results include negative cases, failures, and null findings.
- The final report distinguishes verified historical contribution from prospective counterfactual evidence.
- No claim of necessity, novelty, or causality exceeds the evidence.

## 14. Initial execution plan

1. Audit the latest `main` and research branches and select the canonical source revision for each article and experiment artifact.
2. Build the 17-case manifest and identify missing provenance.
3. Trace the actual CPU-LLM and LLM call paths in the codebase to define the arms without mislabeling hybrid stages as CPU-only.
4. Implement schemas and a minimal runner before large-scale execution.
5. Pilot the protocol on two contrasting cases: one where CPU-LLM appears to have surfaced a meaningful tension, and one where the coverage/hypothesis stage failed or contributed little.
6. Review pilot fairness and scoring before expanding to all cases.
7. Freeze a prospective held-out set and run the blinded evaluation.

## 15. Decision standard

The final conclusion may be:

- **Demonstrated incremental value:** D reliably outperforms A and C on the preregistered primary outcome, with credible uncertainty and reproducible evidence.
- **Stage-specific value:** CPU-LLM improves particular stages, such as evidence coverage or contradiction detection, without improving final hypothesis quality.
- **No demonstrated incremental value:** D does not outperform the relevant baselines under the tested conditions.
- **Inconclusive:** Data, provenance, sample size, or experimental controls are insufficient.

A result that CPU-LLM is useful for evidence organization but not necessary for generating the final articles is a valid and valuable finding. The benchmark must be allowed to reach that conclusion.


## 15. Phase 1 status update — three-case attribution (2026-12-29)

The first three-case provenance follow-up is complete. See:
- `provenance/three-case-attribution-audit.md` for artifact-level findings and blob hashes.
- `provenance/phase1-execution-path-audit.md` for the execution-path analysis and its case-level update.

Current evidence:
- **Grokking × Muon:** a committed Frontier candidate and Deepen receipt directly match the optimizer × misalignment interaction in the article. CPU-LLM's candidate production is verified; exclusivity and incremental advantage over LLM-only remain untested.
- **Epidemic behavioral synergy:** the CPU-LLM scan and receipt verify a broad compound-versus-overlap/offset interaction tension. The exact final awareness × adaptive-rewiring pairing is not established by the inspected candidate examples; its origin remains unknown.
- **Emergent abilities:** the Frontier receipt contains no surviving hypothesis, and the article says the question came from primary literature. This is a verified negative lead-generation case.

No matched LLM-only run has yet been performed. No contemporaneous external-LLM prompt/response or dated human edit log was located in the inspected artifacts for these three cases. These absences are recorded as missing evidence, not proof that the events did not occur.

**Decision:** the repository evidence proves that CPU-LLM made a concrete contribution in at least one case and surfaced a broad tension in another. It does not prove that the same leads could not have been generated by an LLM alone. Phase 1 remains an attribution audit; the causal/incremental claim requires the prospective four-arm experiment in Sections 5 and 9.

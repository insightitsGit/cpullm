# Research Process and Human Validation Report

**Project:** CPU-LLM research program  
**Prepared:** 2026-12-29  
**Evidence base:** CICB Phase 1 retrospective attribution audit, full case-attribution matrix, inspected research runner and CPU-LLM execution path, article READMEs, experiment artifacts, and repository history.  
**Scope:** Document how research leads were generated, checked, experimentally developed, revised, and reported. This is a process and provenance report, not a controlled comparison against an LLM-only workflow.

## Executive statement

The available repository evidence does not support describing this research portfolio as a collection of finished articles automatically written by a general-purpose LLM. It documents a mixed research process in which CPU-LLM was used as a source-grounded discovery and relation-surfacing system in a number of cases, while human researchers selected and framed topics, evaluated leads, designed and implemented experiments, interpreted results, corrected errors, assessed prior work, and wrote or revised the research accounts.

The evidence is strongest for direct CPU-LLM candidate generation in **Grokking × Muon (A1)** and **NFAT5 salt × glucose and VSMC senescence (B1)**, and for article-level attribution of the cross-literature bridge in **Superposition double-edge (A2)**. In several other cases, CPU-LLM surfaced a broad literature tension that humans subsequently formalized and tested. In other cases it did not originate the question, returned no candidate, or its specific contribution could not be established.

The defensible conclusion is therefore specific: **CPU-LLM made a real and documented contribution to the research-discovery workflow, but it was not the sole author or originator of every research question, hypothesis, experiment, or final claim.** The historical audit supports a distinction between CPU-LLM-assisted discovery and automated article generation. It does not prove that an LLM-only workflow could not have generated the same leads; that counterfactual requires a controlled experiment.

## 1. Research workflow

The evidence supports the following process, with case-level variation:

1. **Topic and literature selection.** A research topic or open question was selected, and a relevant literature corpus was assembled or indexed. Some topics began with questions already identified in primary literature rather than being originated by CPU-LLM.
2. **CPU-LLM source-grounded exploration.** Where used, the internal research path processed an authorized source index, extracted or represented relations, searched for cross-source connections and tensions, and produced candidate leads. Frontier, Deepen, and Discovery Synthesis were used in the inspected research path.
3. **Candidate screening and uncertainty preservation.** Candidates were screened and, where appropriate, deepened with evidence, counter-evidence, predictions, confounders, and possible tests. Outputs could remain unverified or blocked from promotion. A candidate was not treated as an established finding merely because the engine produced it.
4. **Human scientific assessment.** Researchers reviewed source relevance and biological, mathematical, or technical coherence; checked prior literature and novelty; rejected weak or convergent leads; and decided whether a candidate merited further investigation.
5. **Experiment and analysis.** Researchers wrote or modified code, selected parameters, ran simulations or model experiments, examined results, and performed robustness or sensitivity checks.
6. **Revision and correction.** Claims and methods were narrowed or corrected when results, statistical checks, or reviewer scrutiny did not support the initial interpretation.
7. **Reporting.** The final research account communicated the resulting claims and limitations. The repository does not contain a complete contemporaneous prompt-and-response or edit history for every drafting step, so the exact contribution of any external LLM to all prose cannot be reconstructed.

This process is not uniform across all cases. The case matrix records the evidence and confidence separately rather than assuming every article followed every stage in the same way.

## 2. Evidence that CPU-LLM was doing more than producing prose

The inspected research runner opens the CPU-LLM appliance, reads an authorized source index, runs the Frontier/Deepen/synthesis path, and saves raw results and receipts. In the inspected runner, synthesis is not passed an external proposal callback and no external provider mode is configured. The core path therefore demonstrates that the recorded candidate-generation workflow can operate through CPU-LLM's internal processing without an external LLM call in that runner.

The repository separately contains external provider adapters, hybrid modes, and optional fallback paths. Their existence is not evidence that they were used in the inspected article lead-generation runs. Conversely, the absence of provider traces in the audited artifacts is not proof that no external LLM was used elsewhere for research assistance, analysis, or writing.

The receipts matter because they preserve intermediate machine outputs, not just polished final prose. For example:

- **Grokking × Muon:** the Frontier receipt contains a candidate joining low-loss-region misalignment and Muon acceleration. Deepen marked it testable while retaining its unverified and promotion-blocked status. The run generated 107 candidates, with successive screening stages reducing the set before 15 were deepened.
- **NFAT5 salt × glucose:** the survey50 senolytic-targets run includes Frontier and Deepen receipts for the high-sodium × hyperglycemia VSMC-senescence lead, including source-backed premises and a test plan. Human review checked biological coherence and novelty and retained it as a hypothesis, not a validated result.
- **Superposition double-edge:** the article README attributes the bridge between training-dynamics and adversarial-vulnerability literatures to Frontier v2 candidates #3/#7, and the corresponding Frontier v2 receipt exists.

These are concrete records of candidate discovery and research assistance. They are not, by themselves, proof that every downstream claim was correct, novel, or exclusively originated by the engine.

## 3. Human scientific work and validation

The case artifacts document substantial work beyond candidate generation. Examples include:

- **Grokking × Muon:** humans ran and revised the 2×2 experiment, added a six-seed revision and robustness runs, examined the proposed mechanism, and identified and corrected an earlier mismatched-weight-decay configuration.
- **Superposition double-edge:** humans designed and ran the sparsity × width factorial experiment, revised the statistical treatment, removed an unstable mediation claim, and narrowed the interpretation.
- **Epidemic behavioral synergy:** humans developed the simulation and robustness/threshold analysis. The reported synergy was regime-dependent and null under fast SIR; the final awareness × adaptive-rewiring pairing is not fully matched to an exact inspected CPU candidate.
- **Collateral-sensitivity cycling:** humans built the evolutionary model and hardened the analysis, separating resistance-steering benefit from the smaller and statistically uncertain CS-specific contribution in the original two-drug setting.
- **Metacommunity stability:** humans built the Ricker metapopulation model and tested local/regional stability, extinction/rescue, and topology.
- **Model collapse:** humans developed and hardened the Gaussian re-estimation model and VAE/MNIST experiments. Later VAE results refined the claim to a bias-dependent threshold rather than treating the initial model as the final word.
- **Tsetlin label-noise sensitivity:** the experiment quantified interactions and reversals of initial expectations. The novelty gate classified the outcome as convergent directions/design rationale with new quantification, not a wholly new discovery.

These examples show the role of empirical and analytical work in turning leads into research claims. A machine-generated candidate is not the same thing as an experimentally supported result.

## 4. Negative and limiting evidence retained

The audit deliberately includes cases that do not support a CPU-LLM-origin claim:

- **ICL:** the article README says the question came from primary literature, was sharpened by a reasoning model, and CPU-LLM was not the lead generator for this topic.
- **Emergent abilities:** the recorded Frontier run returned zero surviving hypotheses; the question came from primary literature and CPU-LLM served a grounding role.
- **Reasoning collapse:** CPU-LLM appears to have contributed partial coverage or grounding, but the final two-dimensional diagnostic is not established as an engine-generated candidate.
- **Flat minima, BatchNorm, Adam vs SGD, Lottery ticket, and Critical brain:** the inspected materials document research and experiment outputs but do not establish that CPU-LLM generated the specific research question or final claim.
- **Grokking plasticity discriminator (A1b):** no separate CPU-LLM receipt was identified. It shares the A1 article artifacts and is not counted as an independently verified engine-generated lead.

Keeping these cases is important. A credible account must show where the system contributed, where it did not, and where the record is incomplete. Omitting failures or ambiguous cases would make the process report less trustworthy.

## 5. What the audit establishes

The audit supports the following statements:

1. The portfolio inventory covers 17 main article cases plus one separately tracked Grokking subcase.
2. CPU-LLM's inspected internal research path is distinct from an external-LLM-only generation path.
3. At least A1 and B1 have direct receipt-level evidence of article-relevant CPU-LLM candidate generation.
4. A2 has strong article-level attribution to a CPU-LLM-generated cross-literature bridge.
5. Several other cases show CPU-LLM surfacing broad literature tensions that humans later developed, while some cases are explicit negative or non-origin cases.
6. Human experimental, analytical, novelty-review, correction, and writing contributions are material and should be attributed rather than erased.

## 6. What the audit does not establish

To avoid overstating the result, the report does not claim:

- CPU-LLM originated every article question or final hypothesis.
- Every final article claim has been matched to an exact candidate receipt.
- No external LLM was used at any point in research or writing.
- Every reported result is novel, correct, or independently replicated.
- CPU-LLM was necessary for the articles to exist.
- CPU-LLM + LLM outperforms LLM-only or conventional RAG + LLM.

The last point is a separate counterfactual question. Historical provenance can show that CPU-LLM actually produced relevant candidates in the recorded workflow. It cannot show what a comparable LLM-only workflow would have produced under the same corpus and resource constraints.

## 7. Recommended description of the research program

A careful public description would be:

> The research program used CPU-LLM as a source-grounded discovery and relational-analysis system to explore scientific literature, surface cross-paper connections and tensions, and generate candidate research leads. Those leads were not treated as findings automatically. Human researchers reviewed the evidence and prior literature, selected and refined questions, designed and implemented experiments, analyzed and stress-tested results, corrected methods and claims where necessary, and prepared the research reports. Repository receipts and experiment artifacts preserve parts of this process, including positive, negative, and inconclusive outcomes. The retrospective audit identifies direct CPU-LLM candidate evidence in multiple cases, while distinguishing it from human-developed results and cases where CPU-LLM did not originate the question.

This description is preferable to either extreme: claiming that CPU-LLM independently created every article, or dismissing the work as generic LLM-generated text. It accurately describes a documented hybrid scientific workflow.

## 8. Evidence files

- research/cicb/reports/full-phase1-retrospective-attribution-audit.md — portfolio-level attribution findings and limitations.
- research/cicb/provenance/full-case-attribution-matrix.md — case-by-case attribution, evidence, and confidence.
- research/cicb/provenance/phase1-execution-path-audit.md — inspected CPU-LLM research execution path.
- research/cicb/provenance/three-case-attribution-audit.md — detailed evidence for Grokking, epidemic synergy, and emergent abilities.
- research/cicb/SPEC.md — definitions and prospective controlled benchmark design.

## Final conclusion

The historical record supports that CPU-LLM contributed real source-grounded research leads and that the resulting portfolio involved substantial human scientific work. It is not accurate to characterize the entire process as an LLM simply writing articles from prompts. The strongest evidence is in the preserved candidate receipts, experiment artifacts, revisions, and negative cases.

The right claim is not that AI was absent. The right claim is that the work was not merely automated text generation: CPU-LLM participated in discovery, and humans performed the scientific assessment and validation. The exact incremental advantage over an LLM-only workflow remains an open empirical question.

# CICB Phase 1 — provenance and execution audit report

**Report date:** 2026-12-29  
**Repository:** insightitsGit/cpullm  
**Report branch:** research/cpulm-incremental-contribution-benchmark  
**Research source revision:** claude/discovery-method-spec-17977756104102  
**Source commit audited:** 3acd3fae76ee2160ec153f6150d4fbd25f0e1482  
**Status:** Interim Phase 1 report. Three case-level audits completed; full 17-case retrospective audit and prospective counterfactual benchmark remain open.

---

## Executive summary

This audit asks a narrow but consequential question:

> Did CPU-LLM contribute to the research leads behind the existing articles, and could an LLM working from the same literature have generated those leads without CPU-LLM?

The repository supports a clear but qualified answer.

1. **CPU-LLM is not merely an LLM wrapper in the audited research execution path.** The inspected runner invokes CPU-LLM's Frontier, Deepen, and Discovery Synthesis components. The direct synthesis call does not pass its optional external-LLM proposal callback, and the runner does not configure the separate hybrid provider mode.
2. **There is direct evidence of CPU-LLM generating a specific research candidate in the Grokking × Muon case.** Its Frontier receipt combines the separately sourced low-loss-region misalignment and Muon-optimizer relations into a testable interaction candidate. Deepen retains and checks that candidate.
3. **There is evidence of CPU-LLM surfacing a broader interaction-sign tension in the epidemic case, but the exact final article hypothesis is not fully traced to the receipt.** The exact awareness × adaptive-rewiring pairing remains unattributed.
4. **There is a documented negative case.** In the emergent-abilities case, Frontier generated candidates but retained no usable hypothesis. The article says the sharp question came from primary literature and CPU-LLM grounded the terrain rather than originating the question.
5. **The LLM-only counterfactual has not been run.** Historical receipts establish what CPU-LLM produced; they cannot establish that an LLM could not independently produce the same result. A controlled, blinded, budget-matched ablation is required.

The present evidence therefore rejects both extreme claims: that CPU-LLM added nothing, and that CPU-LLM originated every research question. The strongest current conclusion is that CPU-LLM demonstrably contributed to at least one specific cross-paper candidate and surfaced a broad tension in another case, while its contribution varies by case and can be zero.

## 1. Audit question and claim boundaries

The primary claim under examination is incremental contribution, not whether the articles are interesting or whether their simulations produced results.

The audit separates four claims:

- **Execution-path claim:** Does the committed research runner use CPU-LLM internal discovery components, or does it outsource initial hypothesis generation to an external LLM?
- **Historical contribution claim:** Is there contemporaneous evidence that CPU-LLM produced a particular lead or candidate?
- **Final-article lineage claim:** Can that candidate be traced through human/LLM refinement into the article's final hypothesis and experiment?
- **Counterfactual contribution claim:** Would an LLM-only system, with equivalent access to the same corpus and comparable resources, produce the same lead?

The first two can be supported by repository code and receipts. The third requires complete case-level provenance. The fourth requires a controlled experiment. These claims must not be conflated.

## 2. Scope and evidence reviewed

### 2.1 Repository-level method and execution

The execution-path audit inspected:

- docs/research/open-problems-frontier/scripts/combined.py
- docs/research/open-problems-frontier/scripts/run.py
- src/cpu_llm/frontier.py
- src/cpu_llm/deepen.py
- src/cpu_llm/compound/discovery/synthesis.py
- src/cpu_llm/compound/discovery/reasoning_panel.py
- src/cpu_llm/compound/providers.py
- src/cpu_llm/compound/hybrid.py
- src/cpu_llm/compound/orchestrator.py
- src/cpu_llm/predicate_llm.py
- experiments/COMBINED-DISCOVERY-METHOD.md

### 2.2 Case-level evidence

Three cases received detailed receipt/article cross-checks:

- Grokking × Muon misalignment
- Epidemic behavioral synergy
- Emergent abilities: mirage versus real

The repository inventory contains 17 main experiment directories. The novelty benchmark contains 18 rows because the Grokking plasticity-discriminator subcase A1b is tracked separately. This report does not imply that all 17 cases have completed equivalent case-level provenance review.

### 2.3 Evidence hierarchy

Evidence was weighted as follows:

1. Raw execution receipt or machine-generated artifact tied to a source revision.
2. Dated code/configuration and commit history.
3. Article, README, or method-document statements.
4. Retrospective narrative without a linked contemporaneous receipt.

A statement in an article that “the engine surfaced” a lead is useful evidence of the author's account, but is not equivalent to a raw receipt proving the exact candidate and its timing.

## 3. Execution-path findings

### 3.1 Research runner

The inspected combined runner:

1. Opens a CPU-LLM Appliance with a research namespace.
2. Reads source rows from its authorized index.
3. Calls the research orchestration path through app.ask with Frontier, Deepen, and synthesis enabled.
4. Saves the raw result and reply to a receipt.
5. Builds synthesis seeds from semantic-reframe frames and relation-table premises.
6. Calls run_synthesis directly with the CPU-LLM application and seeds.
7. Saves synthesis output and operator contribution information.

The direct run_synthesis call does not supply the optional external proposal callback. Its default is None. The runner also does not configure the separate compound hybrid provider mode.

The second inspected runner likewise invokes CPU-LLM research orchestration and saves receipts without configuring an external provider, hybrid mode, or provider callback.

### 3.2 Frontier

The inspected Frontier implementation builds a graph from source-backed relations within an authorized snapshot. It enumerates relation chains and shared-source/shared-target combinations, applies abductive, deductive, and pre-thinker checks, and ranks candidates.

Survivors are explicitly marked UNVERIFIED_HYPOTHESIS. Promotion and index writes remain blocked. This is candidate generation and screening, not empirical confirmation.

### 3.3 Deepen

Deepen examines candidate links against the authorized snapshot, looking for supporting and opposing evidence, predictions, confounders, and possible tests. Its outputs remain unverified and are not written into the index.

### 3.4 Discovery Synthesis

Discovery Synthesis constructs a source-backed relation index, obtains or accepts candidate seeds, applies evidence and coherence gates, recombines candidates, considers alternatives and competing explanations, optionally deepens candidates, and invokes an internal reasoning panel.

The optional external proposal callback is a separate interface. It is not supplied by the audited research runner.

### 3.5 External LLM architecture

The repository contains provider adapters, hybrid producer/reviewer paths, an optional external fallback, and an explicitly configured LLM relation-extraction transport. These capabilities mean that external LLM use is possible in configured applications. Their existence does not prove that they were used in a particular article workflow.

The inspected runner does not activate the external proposal path. However, the method document describes a subsequent LLM reasoning/design stage. The checked-in runner itself does not contain that later stage. Per-case external prompts, responses, model versions, and call metadata remain necessary to establish actual use.

### 3.6 Execution-path conclusion

For the audited source revision, initial candidate generation and internal screening in the committed research runner are CPU-LLM processing, not an external LLM call. This is a verified code-path finding. It is not proof that no separate LLM or human activity occurred outside the runner.

## 4. Case-level attribution findings

### 4.1 Grokking × Muon misalignment

**Finding: Strong, directly evidenced CPU-LLM contribution to the candidate.**

Key artifacts:

- output/open_problems/frontier_grokking/frontier_raw.json  
  Blob SHA: 99d4d4a6467e697fbdd3e52b0e8a26bc59339501
- output/open_problems/frontier_grokking/DEEPEN.json  
  Blob SHA: 1451b9b724b20470775902b81cba82742d931320
- experiments/grokking-muon-misalignment/README.md  
  Blob SHA: 0c168ebf2e9699f59e8df5a5a4ce9d52cf842a90
- experiments/grokking-muon-misalignment/grok_article.html  
  Blob SHA: 1f4ea0bc6c4cd50f6a10a6b189f432795869d624

The Frontier receipt reports 107 candidates generated, 94 passing abductive and deductive checks, 51 passing pre-thinker validation, and 15 deepened candidates.

Candidate #6 states:

> Misalignment of Low Loss Regions and Muon Optimizer may jointly drive Grokking, and their effects may compound.

The receipt cites two distinct source premises: low-loss-region misalignment as a cause of grokking, and Muon as an optimizer that accelerates grokking. It combines them into a testable interaction and supplies a falsification test.

The Deepen receipt preserves the candidate, marks both links supported, and records lead_status=testable. It still marks the item UNVERIFIED_HYPOTHESIS, with promotion blocked and index_write false.

**Attribution:**
- CPU-LLM candidate production: Verified.
- Match to the article's central interaction: Strong match.
- Exclusive origin: Unknown.
- Whether LLM-only could reproduce it: Not tested.
- Full LLM/human refinement lineage: Partially verified.

The two component facts were already in the source literature. The evidenced CPU-LLM contribution is their cross-source composition, not discovery of either component fact.

### 4.2 Epidemic behavioral synergy

**Finding: CPU-LLM contribution to broad tension mining is evidenced; exact final-pair attribution remains incomplete.**

Key artifacts:

- output/open_problems/frontier_epidemic_threshold_scan_net/frontier_raw.json  
  Blob SHA: c91592a68d2fa098fe52203b00c662f7e380abb3
- output/open_problems/frontier_epidemic_threshold_scan_net/gate.json  
  Blob SHA: 9a42563c6cb5757ad3710e266a5cd24f4c3ce634
- output/open_problems/epidemic_interaction/SCAN.md  
  Blob SHA: 329c4ec7d7c0f9f1d00fa4bc50c92651351eacd9
- output/open_problems/epidemic_interaction/FINDING.md  
  Blob SHA: 23a1abdcfbbdc6087b320286a687ff433c80ce7f
- experiments/epidemic-behavioral-synergy/epidemic-behavioral-synergy.html  
  Blob SHA: 9c93625849ee2ee4bc4b05f6fd38addff920b882

The gate records 100 retrieved abstracts, topic-document share 1.0, and 64 relations. Frontier reports 248 candidates generated, 198 passing abductive and deductive checks, and 168 passing pre-thinker validation. The scan notes describe 40 surfaced leads and a split between compound/super-additive and saturate/offset/overlap lead families.

This supports a CPU-LLM contribution to identifying a broad interaction-sign tension in the literature.

The final article tests awareness × adaptive rewiring. The inspected receipt's surfaced examples do not establish that exact pair as the originating candidate. Examples include awareness diffusion with shared-node/network-layer factors, adaptive social contacts with shared nodes, and memory versus non-local transport. The exact final pairing may have been formulated during later human/LLM work or may exist in another artifact not yet located.

Commit history provides chronology for the epidemic study:
- cf310408abf3cc254c603ed39d40b5cd27a58780 — first study commit, 2026-12-20 15:46:32Z.
- 54b46c9d3befe5f5ed2bf96cd53cad28ec2c5e36 — robustness/threshold hardening, 2026-12-20 16:01:41Z.

The later commit characterizes the outcome as a convergent/refinement result, not a wholly new discovery.

**Attribution:**
- CPU-LLM broad interaction-sign mining: Verified.
- Exact awareness × adaptive-rewiring candidate origin: Unknown.
- External LLM and human contribution to final formulation: Partially verified/unknown.
- Whether LLM-only could reproduce the broad tension or exact pair: Not tested.

### 4.3 Emergent abilities: mirage versus real

**Finding: Verified negative case for CPU-LLM lead generation.**

Key artifacts:

- output/open_problems/frontier_emergent_abilities_mirage/frontier_raw.json  
  Blob SHA: ca844332f01b8803fc079ab387ecded7cb6b039b
- experiments/emergent-abilities-mirage-vs-real/README.md  
  Blob SHA: 6eb31fd1359c6daa52ae042b3247d606f1e7323d
- experiments/emergent-abilities-mirage-vs-real/emergent-abilities-mirage-vs-real.html  
  Blob SHA: 9798ba55abb8866b0e9b9fffef1ed2c7df349e0a

The Frontier receipt records 476 chunks, 129 relation edges, 16 candidates generated, and zero surviving hypotheses. Its outcome is insufficient_evidence.

The article states that the scan failed its coverage gate and returned no lead, that the sharp question was taken from primary literature, and that CPU-LLM grounded the terrain only.

**Attribution:**
- CPU-LLM origin of research question: No.
- CPU-LLM grounding contribution: Reported by article; detailed lineage partial.
- Negative candidate-generation result: Verified.
- LLM-only counterfactual: Not tested.

This case must remain in the benchmark. Removing it because the engine failed would introduce success-selection bias.

## 5. Cross-case evidence matrix

| Evidence dimension | Grokking × Muon | Epidemic synergy | Emergent abilities |
|---|---|---|---|
| CPU-LLM raw receipt located | Yes | Yes | Yes |
| CPU-LLM candidate output | Yes | Yes, broad set | Generated candidates, zero survivors |
| Exact final lead matched to receipt | Yes | No, not established | No |
| Deepen receipt located | Yes | Not established in this audit | Not established in this audit |
| External LLM prompt/response located | Not found in inspected artifacts | Not found in inspected artifacts | Not found in inspected artifacts |
| Dated human edit/decision log located | Not found in inspected artifacts | Not found in inspected artifacts | Not found in inspected artifacts |
| Experiment/simulation artifacts | Yes | Yes | Yes |
| Historical CPU-LLM attribution | Strong/verified candidate | Partial | Negative case |
| LLM-only counterfactual run | No | No | No |

“Not found in inspected artifacts” is not equivalent to “did not happen.” The search was limited to the specified artifacts and reviewed paths. Further history and artifact retrieval may find additional records.

## 6. Overall findings

### Finding 1 — CPU-LLM has a distinct internal discovery path

**Status: Supported by source code.**

The audited runner uses source-backed relation structures, deterministic composition, and explicit evidence gates. It does not activate the external proposal callback in Discovery Synthesis. The engine is therefore not accurately described as merely forwarding the research question to an LLM and relaying its answer.

### Finding 2 — CPU-LLM demonstrably generated at least one article-relevant candidate

**Status: Verified for Grokking × Muon candidate production.**

The raw Frontier and Deepen receipts preserve a candidate that directly matches the central interaction in the article. This is meaningful evidence of contribution.

### Finding 3 — CPU-LLM's contribution is not universal

**Status: Supported by the three-case sample.**

The emergent-abilities case is a documented failure to produce a surviving hypothesis. The epidemic case shows broad tension mining but not a fully traceable exact final lead. Contributions vary by case.

### Finding 4 — Exclusive origin and incremental superiority remain unproven

**Status: Not established.**

A CPU-LLM receipt proves that CPU-LLM generated a candidate. It does not prove that an LLM-only system could not generate the same candidate from the same literature. No matched LLM-only baseline has yet been run.

### Finding 5 — Historical LLM/human contribution records are incomplete

**Status: Incomplete provenance.**

The combined-method document describes a later LLM stage for mechanism restatement, quantitative sharpening, confounder identification, simulation design, and pass/fail criteria, followed by human judgment. But the audited case artifacts do not contain the full contemporaneous prompt/response and human decision trail needed to allocate every downstream step.

## 7. What this audit does not claim

This report does not claim:

- CPU-LLM is necessary for scientific discovery.
- LLMs cannot independently generate the Grokking or epidemic leads.
- All final article hypotheses originated in CPU-LLM.
- The number of generated candidates is a measure of scientific novelty or correctness.
- A supported source relation proves the resulting hypothesis.
- Simulation success proves historical authorship or system attribution.
- The three audited cases represent all 17 experiment directories.

Candidate generation, evidence support, novelty, experimental validation, and historical attribution are separate dimensions.

## 8. Required next work

### 8.1 Complete retrospective case coverage

For the remaining experiment cases, locate and cross-check:
- frozen or reconstructable source corpus and source IDs;
- Frontier raw receipt and candidate list;
- Deepen and synthesis receipts;
- gate decisions and configuration;
- exact article hypothesis and earliest available version;
- external LLM prompts, raw responses, model/version and call metadata;
- human decision/edit records;
- experiment code, environment, seeds, raw outputs, and analysis lineage;
- commit timestamps and article revision lineage.

Update the case manifest with evidence paths, blob hashes, provenance status, and explicit unknowns. Do not treat absence from one audited path as proof of non-existence.

### 8.2 Recover external-LLM and human provenance

Search repository history and all relevant research output directories for:
- provider call receipts;
- prompts and completions;
- hybrid gateway logs;
- research notes and decision records;
- intermediate candidate packets;
- simulation-design drafts.

Where the records were never persisted, mark the chain as irrecoverable retrospective provenance rather than reconstructing it from memory as if contemporaneous.

### 8.3 Run the prospective four-arm counterfactual

Use the same frozen corpus, model, task brief, and comparable resource budgets:

- **A: LLM-only** — no CPU-LLM output, graph, relation index, or CPU-derived summaries.
- **B: CPU-LLM-only** — internal candidate generation and screening, no LLM-generated hypothesis or prose.
- **C: Conventional RAG + LLM** — conventional retrieval and the same LLM, without CPU-LLM relation composition.
- **D: CPU-LLM + LLM** — CPU-LLM candidate packet plus the same LLM reasoning/design budget.

For each run, preserve the full prompt, retrieved context, model/version, configuration, tokens, latency, costs, CPU/GPU usage, random seed, raw output, and output hash.

Blind reviewers to arm identity. Score:
- evidence grounding and citation correctness;
- relevance and specificity;
- falsifiability;
- meaningful cross-source relation or tension;
- novelty under a documented prior-art search;
- experimental testability and usefulness;
- calibration and unsupported-claim rate.

The key question is whether each arm produces the same specific lead, not merely whether it mentions the same broad topic.

### 8.4 Predefine decision rules

The benchmark should be allowed to conclude:
- CPU-LLM adds measurable hypothesis-generation value;
- CPU-LLM mainly improves evidence organization/traceability;
- CPU-LLM improves conventional RAG but not LLM-only;
- CPU-LLM contributes only on certain case classes;
- no measurable incremental value;
- evidence remains inconclusive.

Do not tune the rubric after seeing which arm wins.

## 9. Final audit verdict

**Verdict: CPU-LLM's distinct execution path and at least one concrete historical candidate contribution are established. Its incremental advantage over an LLM-only system is not yet established.**

The Grokking receipt is the strongest direct evidence: CPU-LLM composed two source-backed relations into an article-relevant, falsifiable interaction candidate. The epidemic artifacts show broader tension discovery but do not yet trace the exact final pairing. The emergent-abilities case demonstrates a genuine negative outcome.

The appropriate scientific position is neither dismissal nor promotion. CPU-LLM has demonstrated a real form of source-grounded relational candidate generation. Whether that capability improves research discovery beyond a capable LLM with equivalent evidence access remains an open, testable question. CICB's prospective ablation is the required test.

---

## Appendix A — related CICB documents

- [CICB specification](../SPEC.md)
- [Phase 1 execution-path audit](../provenance/phase1-execution-path-audit.md)
- [Three-case attribution audit](../provenance/three-case-attribution-audit.md)
- [Phase 1 artifact and provenance gaps](../provenance/phase1-artifact-gaps.md)
- [Case manifest](../manifests/case_manifest.json)

## Appendix B — terminology

- **Verified:** A contemporaneous artifact directly establishes the specific stage output.
- **Partially verified:** Some stage outputs exist, but the lineage to the final article is incomplete.
- **Retrospective:** An attribution made after the work, without a complete contemporaneous chain.
- **Unknown:** The audited evidence does not establish the claim.
- **Not found in audited ref:** The artifact was not located in the inspected paths/revision. This is not proof it never existed.
- **Counterfactual:** A controlled alternative run that tests what another system would produce under comparable inputs and budgets.

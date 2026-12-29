# CICB Phase 1 — artifact and provenance gaps

**Audit date:** 2026-12-29  
**Repository:** `insightitsGit/cpullm`  
**Research source ref:** `claude/discovery-method-spec-17977756104102`  
**Source commit:** `3acd3fae76ee2160ec153f6150d4fbd25f0e1482`

## What this file means

This is an initial repository-tree and documentation audit. A file being present proves that the Git tree contains that file; it does not prove that the file is a complete, contemporaneous record of how a research lead was generated. Likewise, a missing item in this report means it was not established by this pass, not necessarily that it never existed.

## Confirmed inventory

- The audited branch contains **17 experiment directories** under `experiments/`.
- The branch's `experiments/NOVELTY-BENCHMARK.md` contains **18 rows**: 17 main article cases plus the separately tracked grokking plasticity-discriminator subcase (A1b).
- The Tsetlin label-noise case is represented in the audit and novelty benchmark but has no dedicated `experiments/<slug>/` directory. Its run artifacts and scripts are present under:
  - `output/open_problems/tsetlin_noise/`
  - `tools/research/open_problems/tsetlin_noise/`
- The experiment catalog and article READMEs point to substantial run data under `output/open_problems/`, including Frontier receipts, corpora, gate outputs, simulation results, analysis outputs, and figures.
- The branch contains the discovery method, discovery protocol, novelty gate, hypothesis ledger, realistic pipeline, branch audit, and novelty benchmark. These are useful method records, but they are not substitutes for raw execution provenance.

## Provenance evidence still to verify

For each case, CICB still needs to establish whether the following exist and whether they can be tied to the exact article revision:

1. **Corpus provenance:** source identifiers, retrieval timestamp, query, source snapshot, document text/hash, and corpus manifest.
2. **CPU-LLM execution:** exact Frontier/Deepen invocation, configuration, engine commit, raw outputs, gate decisions, and timestamps.
3. **LLM execution:** exact model/provider/version, system and user prompts, context supplied, raw responses, token settings, and timestamps.
4. **Human contribution:** dated notes or commits showing how a lead was selected, reframed, rejected, or sharpened.
5. **Experiment provenance:** code revision, environment/dependency versions, parameters, random seeds, raw outputs, analysis scripts, and final figures.
6. **Prior-art review:** dated search queries, sources checked, exact claim assessed, and novelty-gate decision.
7. **Article lineage:** mapping from initial lead to hypothesis, experiment, analysis, article versions, and later corrections.

## Specific audit cautions

### Retrospective descriptions

Several READMEs describe the CPU-LLM role in narrative form (for example, “engine surfaced,” “independently surfaced,” or “bridged two literatures”). Treat these as author-reported attribution until a contemporaneous Frontier receipt or equivalent artifact is linked to the exact lead.

### Hybrid pipeline

`experiments/COMBINED-DISCOVERY-METHOD.md` explicitly describes a combined workflow: CPU-LLM grounds candidates; an LLM reasons, sharpens, designs prototypes, and writes; a human judges and approves; simulation/code resolves the hypothesis. It also says the contribution should be credited to the combination rather than either tool alone. CICB must preserve this as the documented workflow hypothesis while independently verifying each case's actual execution path.

### Discovery count and tier labels

The branch audit reports 17 main works and separately identifies the grokking plasticity subcase. The novelty benchmark contains 18 rows. Do not describe this as 18 independent article folders. The tier labels are the branch's current author-maintained classifications, not independent CICB scores.

### Tsetlin

Tsetlin has concrete Gate A, Gate B, RESULTS, JSON, figure, and implementation artifacts. Gate B classifies it as convergent/known directions with novel quantification, not a clean new discovery. It should remain in the benchmark as a valuable case where the stated-open-problem source did not imply that the answer was unknown.

## Next retrieval tasks

- Inspect the JSON receipts and corpora for every case and extract their schema, source identifiers, timestamps, model calls, and lineage fields.
- Search the full repository history for earlier or deleted provenance artifacts and compare the latest versions of each article across `main`, the Claude discovery branch, and relevant research branches.
- Map each experiment README's code and output references to actual paths and record broken or stale references.
- Inspect the actual runner and node implementation to identify every LLM call and distinguish deterministic CPU-LLM processing from LLM-assisted stages.
- Mark each provenance field as `present`, `partial`, `not_found_in_audited_ref`, or `not_applicable`; do not convert absence of evidence into evidence that an event did not occur.

## Interpretation

The repository has enough committed research artifacts to begin a structured retrospective audit. It does **not yet establish**, by itself, the full historical counterfactual needed to answer whether each article or lead could have been generated without CPU-LLM. That requires the provenance reconstruction and controlled ablations specified in `SPEC.md`.

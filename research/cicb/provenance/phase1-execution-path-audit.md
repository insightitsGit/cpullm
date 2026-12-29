# CICB Phase 1 — execution-path audit

**Audit date:** 2026-12-29  
**Repository:** `insightitsGit/cpullm`  
**Source ref:** `claude/discovery-method-spec-17977756104102`  
**Source commit:** `3acd3fae76ee2160ec153f6150d4fbd25f0e1482`

## Executive finding

The committed research runner and the core Frontier/Deepen/Discovery Synthesis path are **CPU-LLM internal processing paths, not LLM-generated hypothesis paths**. In the inspected runner, the external LLM reasoning panel described in the method document is a subsequent, separate stage. The checked-in runner does not configure or pass an external provider to Discovery Synthesis, and it does not request the compound hybrid provider mode.

This is a code-path finding about the audited source revision, not proof that no human or external LLM was used outside the committed scripts when producing the final articles.

## 1. The actual checked-in runner

### `docs/research/open-problems-frontier/scripts/combined.py`

The runner:
- Opens a CPU-LLM `Appliance` with a research namespace.
- Reads source rows from the appliance's authorized index.
- Runs `app.ask("Frontier: ...", orchestration=ORCH)`, where `ORCH` is `mode='research'`, `deepen_top=2`, `synthesis='auto'`, and a time budget.
- Saves the raw result and reply to a receipt.
- Builds candidate seeds from semantic-reframe frames and relation-table premises.
- Calls `run_synthesis(..., seeds=seeds, app=app, ...)` directly.
- Saves the synthesis receipt, including seeds and operator contributions.

The direct `run_synthesis` call does not pass its optional `external` proposal callback. The default is `None`. Thus the optional external proposal branch in Discovery Synthesis is not activated by this runner.

### `docs/research/open-problems-frontier/scripts/run.py`

This runner similarly calls `app.ask` with the research orchestration options and saves receipts. It does not configure an external provider, a hybrid mode, or a provider callback.

## 2. CPU-LLM internal discovery work

### Frontier

`src/cpu_llm/frontier.py` documents and implements a bounded relation-graph search over one authorized snapshot. It:
- builds a graph from source-backed relations;
- enumerates two- and optionally three-edge chains, shared-target pairs, and shared-source pairs;
- applies abductive, deductive, and pre-thinker validation;
- ranks survivors;
- labels every survivor `UNVERIFIED_HYPOTHESIS` and blocks promotion/index writes.

The inspected implementation contains deterministic graph, relation, lexical, evidence, and filtering logic. It is not a call to a hosted LLM.

### Deepen

`src/cpu_llm/deepen.py` examines a supplied candidate against the same authorized snapshot. It checks evidence for and against links, predictions, confounders, and test plans. Its module contract also says outputs remain unverified and are not written to the index.

### Discovery Synthesis

`src/cpu_llm/compound/discovery/synthesis.py`:
- builds a source-backed relation index;
- obtains Frontier and Invention candidates unless explicit seeds are supplied;
- applies hard evidence and coherence gates;
- recombines candidates and explores alternatives/competing explanations;
- optionally deepens candidates;
- runs the internal reasoning panel;
- reports corpus-scoped novelty and keeps promotion blocked.

Its optional `external` callback is a separate injection point. It defaults to `None`. In the inspected `combined.py` call, it is not supplied.

### Eighteen-node reasoning panel

`src/cpu_llm/compound/discovery/reasoning_panel.py` calls the repository's internal reasoning registry and computes fuzzy, compositional, possibilistic, probabilistic, inductive, evidential, causal, deductive, abductive, argumentation, nonmonotonic, modal, counterfactual, analogical, case-based and rough-set readings, with other modes marked not applicable where appropriate.

Important measurement caution: these outputs are advisory and do not alter the hypothesis score or evidence gate. Some numerical readings are constructed from source coverage/chain strengths and should not be treated as independent empirical confirmation. CICB should evaluate the actual evidence-backed candidate and downstream outcome, not simply count a high node score as a discovery.

## 3. Where external LLM calls can occur

The repository does contain a separate external-intelligence architecture:

- `src/cpu_llm/compound/providers.py`: provider adapters for hosted and local OpenAI-compatible models.
- `src/cpu_llm/compound/hybrid.py`: policy- and budget-gated provider calls for producer/reviewer modes.
- `src/cpu_llm/compound/orchestrator.py`: optional `ExternalLLMFallback`, which is disabled unless an application supplies an enabled fallback and a permitted trigger occurs.
- `src/cpu_llm/predicate_llm.py`: explicitly configured OpenAI-compatible relation extraction transport.
- `src/cpu_llm/compound/discovery/synthesis.py`: optional external proposal callback, not used by the inspected research runner.

The external gateway checks strict mode, operator feature flags, tenant disclosure policy, provider permissions, data classes, token/cost/call budgets and deadlines. Its outputs are recorded as external outputs and are not inherently treated as verified evidence.

The presence of these capabilities in the repository does not establish that they were used in the 17 article workflows. The inspected discovery runner does not activate them.

## 4. The LLM stage described in the method

`experiments/COMBINED-DISCOVERY-METHOD.md` defines a later LLM reasoning panel after CPU-LLM grounding. Its described tasks include:
1. restating the candidate mechanism;
2. sharpening a quantitative, falsifiable prediction;
3. identifying confounders;
4. designing a minimal simulation;
5. proposing preregistered pass/fail criteria.

The document explicitly says the combination is credited, not either tool alone, and that humans judge and approve gates. However, the document is a method specification. The checked-in `combined.py` runner itself ends at CPU-LLM receipts and synthesis receipts; it does not contain the subsequent LLM reasoning-panel call or the human approval interaction.

Therefore the most accurate current attribution is:

- **CPU-LLM:** demonstrably capable, in the checked-in runner, of source-grounded candidate generation, relation recombination, internal screening, evidence-link analysis, and unverified hypothesis/test-plan outputs.
- **External LLM:** described as a later reasoning/design/writing contributor in the combined method; per-article usage and exact prompts/responses remain to be established.
- **Human:** documented as the approver and research decision-maker; per-case interventions and edits remain to be established.
- **Simulation/code:** supplies the experimental result for the simulation-resolved cases; per-case code/run lineage is in the artifact inventory and still needs detailed mapping.

## 5. Consequence for the benchmark

Do not define the comparison as “CPU-LLM versus LLM” until the stages are separated. The meaningful ablations are:

1. **LLM-only:** same frozen literature corpus and same task brief, no CPU-LLM candidates, graph, receipts or relation-derived seeds.
2. **Conventional retrieval + LLM:** same corpus, conventional retrieval baseline, no CPU-LLM relation graph or synthesis.
3. **CPU-LLM-only:** source-grounded candidates and internal reasoning/screening, no external LLM reasoning, experiment-design or prose generation.
4. **CPU-LLM + LLM:** identical CPU-LLM candidate packet plus the same external LLM reasoning/design budget as arm 1.

Human review must be held constant and blinded at the scoring stage. Simulation code must be kept separate from hypothesis-generation scores.

## 6. Next implementation/retrieval work

1. Inspect each article's corresponding Frontier receipt, corpus snapshot, Deepen receipt and simulation code to map exact provenance.
2. Identify which article README claims map to a concrete `frontier_raw.json`, `DEEPEN.json`, `gate.json`, or equivalent receipt.
3. Search commit history for external LLM prompts, response logs, and dated human notes associated with each lead.
4. Inspect the runner configuration and receipt metadata for model/provider identity and external call counts; do not infer zero calls merely because a provider abstraction exists or is absent from one artifact.
5. Build a stage-level attribution table with fields `cpu_candidate_present`, `external_llm_prompt_present`, `external_llm_response_present`, `human_edit_record_present`, `simulation_run_present`, and confidence label.

## Bottom line

The repository supports a meaningful claim already: **CPU-LLM's discovery path is not simply an LLM wrapper.** The inspected Frontier/Deepen/Synthesis path uses source-backed relation structures, deterministic composition and explicit gates to produce unverified candidates. But whether those candidates materially changed the final article leads, and whether an LLM could have generated the same leads without them, remains an empirical counterfactual. This audit narrows the question; it does not answer it prematurely.


## 7. Three-case artifact attribution follow-up (2026-12-29)

A follow-up inspected the actual Frontier receipts and article sources for Grokking × Muon, epidemic behavioral synergy, and emergent abilities. Full findings and blob hashes are recorded in [three-case-attribution-audit.md](three-case-attribution-audit.md).

### Grokking × Muon — direct candidate match

- Frontier receipt: `output/open_problems/frontier_grokking/frontier_raw.json`, blob SHA `99d4d4a6467e697fbdd3e52b0e8a26bc59339501`.
- Deepen receipt: `output/open_problems/frontier_grokking/DEEPEN.json`, blob SHA `1451b9b724b20470775902b81cba82742d931320`.
- Frontier candidate #6 explicitly combines low-loss-region misalignment and the Muon optimizer as a jointly driving interaction for grokking.
- The receipt cites the two component premises separately and provides a falsification test. Deepen records both links supported and `lead_status=testable`, while keeping promotion blocked.
- Finding: CPU-LLM's production of this candidate is verified. Exclusive origin and superiority to an LLM-only baseline are not established.

### Epidemic behavioral synergy — broad tension verified, exact pair not yet verified

- The epidemic scan gate records 100 abstracts, topic share 1.0, and 64 relations.
- Frontier receipt `output/open_problems/frontier_epidemic_threshold_scan_net/frontier_raw.json` reports 248 candidates and 40 surfaced leads.
- `SCAN.md` records compound/super-additive and saturate/offset/overlap lead families.
- However, the inspected receipt's examples do not establish the exact final awareness × adaptive-rewiring pair as the originating candidate. It contains other combinations involving awareness, adaptive contacts, shared nodes, memory, and transport.
- Finding: CPU-LLM contribution to broad interaction-sign mining is verified; exact final-pair origin remains unknown pending a matching receipt or contemporaneous decision/prompt record.

### Emergent abilities — negative case

- Frontier receipt `output/open_problems/frontier_emergent_abilities_mirage/frontier_raw.json` records 16 candidates generated but zero surviving hypotheses, with `insufficient_evidence`.
- The article states that the sharp question was taken from primary literature and CPU-LLM grounded the terrain only.
- Finding: a verified negative CPU-LLM lead-generation case. Preserve it in CICB.

### External LLM and human provenance

No contemporaneous external-LLM prompt/response or dated human edit log was located in the inspected artifacts for these three cases. This is recorded as `not found in audited ref`, not proof that no such activity occurred elsewhere. The exact model, prompt, context, timing, and human decisions remain unknown for retrospective attribution.

### Revised conclusion

The three cases show that CPU-LLM can generate a source-grounded cross-paper candidate (Grokking) and surface a broad corpus tension (epidemic), while also producing no usable lead when coverage/semantic evidence is inadequate (emergent abilities). They do not prove that an LLM-only system could not reproduce those contributions. That requires the prospective, blinded, budget-matched CICB arms already specified in SPEC.md.

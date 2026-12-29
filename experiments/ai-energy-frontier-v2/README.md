# AI Energy Bottlenecks — Frontier V2

**Status: research preparation only.** This branch preserves the original experiment and records the next corpus and evaluation protocol. No corpus has been ingested and no new Frontier or SUN run is claimed by this commit.

## Research question

Can Frontier discover useful, non-obvious relationships among AI workload energy, accelerator/memory behavior, thermal limits, facility power, and grid constraints? Can SUN improve the semantic reliability of those candidate relationships without suppressing unresolved but potentially useful hypotheses?

The target is not a generic list of AI infrastructure problems. We want testable mechanisms and boundary conditions, with measured quantities and source-level provenance.

## What the historical experiments already established

- The original 64-paper corpus contains 1,054 chunks and nine holdout findings. The first regex-based Frontier run returned 23 candidates for the AI-energy prompt, but the holdout review found **0 full and 2 partial** rediscoveries.
- The dependency-parser/encoder-bridge rerun returned 50 AI-energy hypotheses, with the same leading candidate family. The top candidate linked matrix-vector products, compute, and AI applications, but the cited passages did not establish a coherent energy mechanism.
- The later specificity ranking and Deepen checks improved screening and surfaced contrary evidence, but did not make source-link support equivalent to scientific validity.
- A separate fixed-run review showed the risk clearly: exact links could be supported while the composition was conceptually wrong. Therefore, V2 must score **composition validity, scope, mechanism, measurement, and novelty separately**.

Historical controls:
- `docs/reviews/2026-11-21-frontier/report.md`
- `docs/reviews/2026-11-21-frontier-v2/report.md`
- `docs/reviews/2026-11-21-frontier-v3/report.md`
- `docs/reviews/2026-11-21-ai-bottlenecks-fixed-run/report.md`

## V2 corpus design

Target **80–120 unique papers/reports**, with five balanced evidence strata:

| Stratum | Target | Include |
|---|---:|---|
| Inference energy and serving | 20–25 | Request and token energy, prefill/decode, batching, concurrency, reasoning/agentic workloads, throughput/W |
| Training power and distributed systems | 15–20 | Job power elasticity, power caps, GPU utilization, synchronization, scaling efficiency, workload scheduling |
| Memory and data movement | 15–20 | HBM, KV cache, memory hierarchy, HBF/SSD offload, PCIe/NVLink, data movement energy |
| Thermal and facility operations | 15–20 | Cooling, thermal constraints, rack density, power profiles, whole-facility conversion, utilization and queuing |
| Grid and energy supply | 15–20 | Interconnection, transformers, electricity supply, flexible loads, siting, storage, demand response |

The first frozen V2 snapshot is now committed under `fixtures/`. CI retrieved 116 unique abstracts across the five query buckets, added all 15 curated empirical seed papers, then retained **105** after an auditable title/abstract screen (11 exclusions). The retained bucket counts are inference 25, training 17, memory 25, thermal/facility 22, and grid 20. The manifest records every exclusion and source. This is an initial relevance screen, not a full scientific-quality or novelty review.

The committed `fixtures/corpus.json` and `fixtures/manifest.json` make the run reproducible without another API fetch. To refresh the snapshot, run `prepare_corpus.py` followed by `screen_corpus.py`; the corpus workflow validates and freezes the curated output. Keep the category counts visible; do not let one popular phrase dominate the corpus.

### Content and licensing

- For arXiv sources, ingest title + abstract only by default. arXiv makes abstract metadata available under CC0; do not assume the paper's full text has the same licence.
- Ingest full text only after verifying the exact article licence permits it. Record the licence and source URL in the manifest.
- For IEA, NREL/NLR, Nature Scientific Data, and journal sources, preserve bibliographic metadata and use only content whose reuse terms have been checked. A public URL is not, by itself, a licence.
- Keep raw source text, normalized chunks, and the manifest traceable to stable source IDs and content hashes.

## Candidate research dimensions (not claims)

Frontier should receive the corpus, not these answers. These are evaluation dimensions for the human review after generation:

1. Request energy versus token-normalized energy; fixed setup/prefill cost versus marginal decode cost.
2. Workload mix, reasoning depth, output length, batching, concurrency, and energy per completed task.
3. HBM/KV-cache capacity and bandwidth versus energy costs of offloading to CPU memory, HBF, or SSD.
4. Accelerator utilization, power limits, and workload-specific power elasticity.
5. Joint compute/cooling control and the possibility that GPU-side savings shift demand to cooling or other facility components.
6. Rack power density, transient load variation, transformers, grid interconnection, and the value/cost of flexible operation.
7. Hardware generation improvements versus workload saturation and actual useful work per joule.

Include contrary evidence and negative results. In particular, do not let the corpus imply that higher GPU power always means higher useful throughput, that token energy is a sufficient objective, or that grid bottlenecks explain every local workload limit.

## Retrieval and ingestion protocol

1. Fetch five arXiv query batches (see `SOURCES.md`), up to 40 abstracts per batch, plus the 15 curated seed IDs.
2. Deduplicate on canonical arXiv ID; keep the newest version and retain the original submission date and categories.
3. Apply the version-controlled title/abstract screen. The current snapshot retains 105 records from 116 retrieved; all exclusions and non-encountered exclusion rules are recorded in the manifest. Review these decisions before treating the corpus as scientifically complete.
4. Add a manifest row for every retained source: stable ID, title, authors, date, URL, categories, source type, licence, content mode (abstract/full text), evidence class (measurement/model/simulation/survey/report), workload, hardware generation, and whether results are measured or projected.
5. Ingest into a fresh namespace and state directory, never `ai_bottlenecks_frontier`. Do not write hypotheses or SUN annotations to the production index.
6. Run the KB coverage gate. Require `topic_document_share >= 0.70`, then inspect category balance and `scoped_edges`; coverage alone does not prove useful relational density. For this intentionally multi-stratum corpus, the gate's validation scope is the broad domain anchor `AI power GPU`, while the actual Frontier discovery prompt remains `AI energy bottlenecks`. Keep these separate: a single narrow phrase would incorrectly label valid memory, facility, or grid papers as off-topic. If the broad scope gate fails, inspect the per-document report and revise the audited corpus or scope; do not force a starved corpus.
7. Save corpus, manifest, gate, raw Frontier receipts, timing, parser choice, relation counts, and environment metadata.

Use the prepared multi-bucket fetcher first:

```bash
python experiments/ai-energy-frontier-v2/prepare_corpus.py
python experiments/ai-energy-frontier-v2/screen_corpus.py
```

It writes title/abstract-only records and a detailed query/source manifest to the exact cache directory expected by the runner. Review the manifest, remove off-topic records, and update both the corpus and manifest counts after every exclusion.

Run each replicate with a unique immutable run ID:

```bash
python experiments/ai-energy-frontier-v2/run_frontier.py --run-id=r1
python experiments/ai-energy-frontier-v2/run_frontier.py --run-id=r2
python experiments/ai-energy-frontier-v2/run_frontier.py --run-id=r3
```

For a narrower question on the same frozen corpus, pass a topic after the run ID, for example `--run-id=inference-r1 "Inference energy"`. Every run receives a copied corpus/manifest, separate output directory, namespace, and state. The wrapper refuses to overwrite an existing run or silently fall back to a one-query fetch. The existing Frontier runner performs the 0.70 topic-coverage gate before discovery. For the multi-stratum V2 corpus it validates against `AI power GPU`, separately from the discovery prompt, `AI energy bottlenecks`. Do not force a failed gate.

## Frontier evaluation

- Use the current dependency parser, encoder bridge check, specificity ranking, screen, and Deepen lead checks. Record the exact code revision and parser model.
- Run the broad prompt `Frontier: AI energy bottlenecks.` plus narrower prompts for inference energy, memory/data movement, power-flexible training, and data-centre/grid constraints.
- Run each prompt three times on the same immutable snapshot. Compare IDs and ordering; report any variation.
- Preserve every candidate, including weak and rejected candidates. Report candidates generated, each filter's pass/reject counts, source support, relevance, novelty, Deepen status, stop reason, runtime, and memory.
- Every output remains `UNVERIFIED_HYPOTHESIS`; `promotion=blocked`; `index_write=false`.

## Holdouts and novelty

Do not repeat V1's aggressive lexical deletion, which removed large amounts of useful surrounding evidence. Instead:
- Reserve 8–10 independent source documents as a blind holdout set; do not ingest their abstracts, text, metadata summaries, or findings into V2.
- After Frontier runs, have an evaluator compare candidates to the holdout findings using semantic adjudication and exact evidence, not substring matching.
- Separate rediscovery from novelty. A candidate that is already directly studied may be a valid rediscovery but is not a new research contribution.
- Conduct independent literature novelty review only after Frontier has frozen its candidate list. Record search date, queries, and contrary/overlapping work.

## SUN shadow evaluation

SUN is a separate evaluator, not a hypothesis generator and not an automatic filter that deletes candidates.

### First adapter milestone

`tools/research/open_problems/frontier_sun_adapter.py` is a research-only v0 boundary. It verifies the immutable chunk snapshot, exact chunk quote offsets, chunk hashes, source-manifest hash, Frontier status, and declared scope fields. It then uses the existing `semantic_atoms.parse_clause` grammar for direct proposition and explicit-condition matching. It does **not** call the production SUN route, execute the deductive node, prove arbitrary multi-hop chains, or infer transitivity. A candidate needing an unapproved bridge remains unsupported or under-specified. `proof_replayed=false` is explicit on direct matches.

The Frontier runner now exports the exact ingested chunks and their hashes as `source_chunks.json`. The V2 wrapper now runs the normalizer automatically after each successful Frontier pass. A single `run_frontier.py` invocation therefore produces the raw Frontier receipt, exact chunk bundle, `sun_evaluation.json`, and `sun_evaluation_summary.json` in the same immutable run directory. If you need to re-evaluate an existing frozen receipt after changing the adapter, run:

```bash
python tools/research/open_problems/normalize_frontier_for_sun.py \
  --run-dir output/open_problems/frontier_AI_energy_bottlenecks_ai-energy-v2-r1
```

The test suite contains 26 synthetic adapter cases in `tests/research/test_frontier_sun_adapter.py`, one raw-receipt normalization integration test in `tests/research/test_frontier_sun_normalizer.py`, and one frozen-corpus integrity test in `tests/research/test_ai_energy_corpus_fixture.py`. GitHub Actions passed all **28 tests** and compiled the research scripts on Python 3.12 (run [#50](https://github.com/insightitsGit/cpullm/actions/runs/52377681720)). This v0 is a provenance and abstention gate, not yet the full SUN semantic proof adapter.

**Integration status:** the production `semantic_understanding_node.py` remains an opt-in, post-engine specialist for unresolved request/scenario inputs, enabled by `CPU_LLM_SEMANTIC_NODE=1`. The research-only normalizer now accepts frozen Frontier receipts and routes them through the v0 provenance/ground-clause adapter. This is not a production SUN integration and does not execute the deductive node. Do not claim scientific verification from a direct source match or a parser abstention.

For each frozen Frontier candidate:
1. Convert only explicit source-supported relations into typed propositions, preserving subject/object direction, modality, negation, quantifiers, conditions, time, workload, hardware, and measurement boundary.
2. Keep source facts separate from assumptions and proposed bridge premises.
3. Validate each proposition against exact cited source spans and hashes.
4. Check whether the composition actually follows. Similarity, shared head nouns, and co-occurrence are not proof.
5. Return one of: supported under stated assumptions, contradicted, under-specified, unsupported bridge, or parser out-of-grammar.
6. Preserve unresolved candidates for human review. Never convert a failed parse into a false claim of scientific falsity.
7. Keep SUN in shadow mode: `promotion=blocked`, `index_write=false`; no production writes and no changes to ordinary engine routing.

Compare Frontier-only versus Frontier+SUN on precision, false acceptance, false rejection, scope/modality preservation, evidence-span validity, holdout rediscovery, and human-rated usefulness. SUN agreement is not ground truth.

## Exit criteria

Do not call the experiment successful because it returns 50 hypotheses. A credible result requires:
- balanced, audited KB coverage;
- reproducible outputs and complete provenance;
- at least one candidate judged mechanistically coherent and independently testable;
- a falsification plan with operational variables and measurable outcomes;
- independent novelty review;
- SUN's false-acceptance and false-rejection behavior reported, including unsupported grammar cases;
- no regressions or production-side effects.

## Execution limitation at preparation time

This repository review can recover the code, fixtures, historical receipts, and literature sources. The current ChatGPT session does not have the CPULLM runtime, PostgreSQL/pgvector instance, cached encoder, or local model environment needed to perform ingestion and execute Frontier/SUN. The branch now includes a frozen 105-abstract corpus, the existing Frontier runner, a guarded V2 wrapper, exact chunk export, a raw-receipt normalizer, the provenance-first SUN adapter, and CI tests. Corpus retrieval and screening were executed successfully in GitHub Actions. PostgreSQL ingestion, Frontier discovery runs, and scientific hypothesis review have **not** been executed because this session has no CPULLM runtime, PostgreSQL/pgvector instance, cached encoder, or local model environment. No research results are fabricated.

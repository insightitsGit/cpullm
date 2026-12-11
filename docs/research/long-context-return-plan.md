# Long-context reasoning: research checkpoint and return plan

## Frozen checkpoint
Branch research/long-context-multihop. Latest validated workflow 48738531707 (#53), 45 pytest tests passed; archived b8131af. No merge to main. Spatial predicate run 48738136559 archive a442c7c; Cartesian geometry ce41eff; transforms accef17; directional 642422f; metric bf55a53. Independent verifier covers entailed metric certificates only; separate SQLite spatial store, no unified production route. Preserve these modules as optional research capabilities; do not make spatial integration a prerequisite for the original benchmark.

## Original question
Can CPU-LLM retrieve all necessary evidence and derive correct multi-hop answers from long, distracting natural-language contexts with bounded CPU resources, rather than merely increasing vector retrieval recall?

## Verified evidence to date
- Frozen prior HotpotQA grouping: 48 pilot +7.71 F1; disjoint 96 follow-up +0.97 (CI -3.24 to 4.97). No established grouping benefit.
- Synthetic matched retrieval: TF-IDF and graph both 100% evidence recall, both 15/20 entailed. No retrieval superiority.
- Persistent relational memory: 9990 rows, median 290.461 ms snapshot scan vs 10.857 ms persistent query, 26.75x; synthetic disconnected distractors, excludes ingestion.
- Goal-directed ordering: 256 edges, 511 states, 31.169 ms single run; original exhausted budget at 20 edges. 120 randomized graphs matched original verdicts across ordering/taxonomy/physical part; not universal equivalence.
- Spatial extension verified in focused regression; not evidence of natural-language long-context improvement.

## Preregistered next experiment
1. Freeze public dataset versions and hashes. Start with ProofWriter depth 0-5 or RuleTaker for controlled natural-language inference, then HotpotQA distractor and MuSiQue for open-domain multi-hop. Use fixed seed 20261210, disjoint development and evaluation sets; record exact IDs before evaluating. Initial target 100 held-out cases per dataset where available, stratified by hop depth. Do not select by parser success.
2. Audit existing dataset adapters and actual VectorPrism encoder/configuration; pin model revision, CPU execution, corpus and tokenization. No gold support in retrieval or query planning. Gold evidence only in explicitly labeled oracle diagnostic and scoring.
3. Compare BM25, TF-IDF, standard dense, VectorPrism, VectorPrism plus graph expansion, persistent graph plus goal inference. Keep identical corpus, query and retrieval budget (top 5/10/20 chunks and report token counts). Where methods cannot enforce matched budget, report separately. Use same downstream reader for retrieval comparisons; separately compare deterministic inference with reader and oracle-evidence inference. Unsupported relation types abstain, not silently mapped.
4. Metrics: complete supporting evidence recall, support precision, answer EM/F1, proof correctness and coverage, abstention, wrong-answer rate, p50/p95 CPU query latency, ingestion time, storage and peak RSS. Report all cases and parser-supported subset separately, with denominators. Paired bootstrap confidence intervals for differences; no tuning on held-out set.
5. Failure taxonomy: missing retrieval, entity ambiguity, unsupported relation/extraction, incomplete proof, contradiction, budget exhaustion, answer realization. Archive per-case predictions, evidence IDs, receipt, timings, environment and commit. Report failures as well as successes.
6. CI smoke test first, then frozen evaluation. No claim of solving long-context reasoning unless supported by held-out results; no novelty claim without prior-art review.

## Immediate implementation gate
Inspect existing HotpotQA scripts and corpus, locate controlled benchmark adapter, implement deterministic manifest and scorer before adding new reasoning features. Actual dataset access and dense model download remain unverified in CI. Existing local PostgreSQL knowledge bases are not available in this chat runtime. Use CI for execution, and report any unavailable dependencies rather than substituting synthetic results.

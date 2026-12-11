# Long-context multihop research

Experimental only. No production routing changes.

## Run
From an installed development checkout:
`python -m pytest -q tests/test_research_multihop.py tests/test_inference.py`

The research_multihop module accepts authorized source rows directly, without PostgreSQL.
Compare deduce(rows, request), explore_inference(rows, request), and explore_symbolic(rows, request).
For learned channels pass the appliance's actual endpoint encoder, enabled heads and calibrated thresholds.
Do not treat synthetic tensors as trained encoder results.

## Evaluation
Use identical source snapshots, query sets and output evidence budgets. Report complete supporting-document recall, answer accuracy, conflict and abstention accuracy, proof replay, ingestion time, query time, and memory separately.
Include disconnected and connected distractors, alternative paths, missing links, negation, paraphrases and homonyms.
Evaluate HotpotQA, MuSiQue and 2WikiMultiHopQA on held-out examples; preserve original documents and labels separately.
Compare BM25, dense retrieval, VectorPrism, symbolic selection, learned-channel selection and oracle evidence.
Report unsupported relation types separately rather than silently dropping cases.

## Limitations
Exact lexical identity only; no alias merging or semantic parser expansion. The symbolic graph uses existing edge construction, not closed-cycle search. All graph relations currently have symbolic support, so vector matches alone may not change selection; learned ranking/expansion remains unimplemented.
Snapshot scanning is not indexed retrieval. Input size caps are not hard time/RSS caps.
Subset proof receipts do not certify completeness over the original snapshot.
No tests or real benchmark runs have been verified in the airplane chat environment.


## Living implementation specification — 2026-12-10

Parent: codex/travel-research-handoff. Research branch: research/long-context-multihop.
Goal: determine whether existing CPU-LLM retrieval and reasoning mechanisms recover distant, low-query-similarity evidence and produce independently verified multi-hop conclusions. Do not equate retrieval success with reasoning success.

### Work ledger
| Step | State | Evidence |
|---|---|---|
| Inspect existing inference, graph, cycle and channel architecture | Source reviewed | Existing modules and design docs |
| Temporary PostgreSQL installation | Blocked | No package/network access in chat runtime |
| Standalone in-memory transitive closure pilot | Executed, simplified | 2–10 edges succeeded in selected cases; 20 edges and high distractor counts exposed depth/operation caps |
| Standalone TF-IDF versus graph pilot | Executed, simplified | Six synthetic cases; top-8 baseline disadvantaged by evidence budget |
| Equal-output-budget audit | Executed, simplified | Both methods recovered all evidence on four easy corpora, 20 order permutations each |
| Connected distractor audit | Executed, simplified | TF-IDF complete recall 0/20 per configuration; graph 20/20; fixed synthetic corpora, not independent samples |
| Research branch and in-memory inference adapter | Committed, untested | 80f2fd3 |
| Initial regression tests and verdict corrections | Committed, untested | 8c1fe97, f631a20 |
| Scope, competing paths and proof replay tests | Committed, untested | f5101fc |
| Symbolic graph and channel adapter | Committed, untested | d1a1d02 |
| Symbolic regression tests | Committed, untested | 0ce4d5a |
| Endpoint encoder injection | Committed, untested | 9c599e4 |
| Input and edge caps | Committed, untested | 91650ed |
| Research protocol | Committed | 856c4b4 |

Pilot scripts/results were created in the chat sandbox, not committed to this repository. Recover and archive them before claiming repository-level reproducibility. No actual CPU-LLM benchmark results have been produced by this research branch yet.

### Architecture and invariants
Authorized snapshot -> original inference and graph extraction -> symbolic/optional learned candidate discovery -> union of candidate source chunks -> original PreparedInference -> independently replayed proof.
Storage is replaceable; inference rules are not replaced. Vector scores nominate, never establish facts. Preserve exact source spans, negative evidence, version metadata and authorization. Do not silently truncate or merge ambiguous identities. Subset receipts are not full-snapshot completeness guarantees.

### Remaining work in execution order
- [ ] P0 Audit adapter against exact upstream signatures and data structures (extract_facts, edge_record, key, evaluate_connection, tensor fields and channel receipt keys). Fix any mismatches before further claims.
- [ ] P0 Run original inference tests and all nine new test functions; record actual counts, failures, environment and commit SHA.
- [ ] P0 Verify scope isolation, deterministic ordering, negative evidence, independent receipt replay and cap behavior; add explicit resource-limit tests.
- [ ] P0 Archive pilot scripts and JSON results with provenance; distinguish prototypes from actual engine.
- [ ] P1 Refactor repeated snapshot preparation and closure calls; measure extraction, graph construction, selection and inference separately.
- [ ] P1 Implement bounded open-path candidate ranking, preserving alternate paths and relevant contradictions; test connected distractors and cap exhaustion.
- [ ] P1 Expand relation extraction conservatively with exact source-span support, negation, modality and temporal tests; do not conflate containment, location and physical part.
- [ ] P1 Implement explicit alias evidence and ambiguity handling; no similarity-only identity merges.
- [ ] P1 Connect real VectorPrism encoder and calibrated channel configuration; verify tensor contracts and batch behavior.
- [ ] P1 Implement learned candidate ranking/expansion and ablations; current encoder injection alone does not establish a retrieval improvement.
- [ ] P2 Recover archived real benchmark samples or obtain HotpotQA, MuSiQue and 2WikiMultiHopQA; record dataset versions and splits.
- [ ] P2 Compare BM25, TF-IDF, iterative retrieval, dense RAG, VectorPrism, symbolic and learned variants, and oracle evidence at matched output budgets; report computational budgets separately.
- [ ] P2 Measure complete evidence recall, answer accuracy, proof correctness, abstention/conflict, latency and memory; include unsupported questions in denominator.
- [ ] P2 Run production PostgreSQL/pgvector integration and tenant-isolation checks when infrastructure is available.
- [ ] P3 Review prior art, reproduce on held-out corpora, document negative results and write final report. No claim of solving long-context reasoning until evidence supports it.

### Acceptance gates
1. Runtime: original and new regression tests pass on recorded commit.
2. Safety: no unauthorized source, unsupported inference or silent resource truncation; proofs replay.
3. Retrieval: measured improvement over strong matched-budget baselines on held-out data, with uncertainty reported.
4. Reasoning: answer and proof accuracy improve or limitations are explicitly quantified.
5. Reproduction: scripts, inputs, configuration, results and environment archived.
6. Production: separate review and explicit merge decision; this branch is experimental.

### Update policy
After each change append commit SHA, changed files, test command, observed results, blockers and next action. Use states planned, committed/untested, executed/pass, executed/fail, blocked. Never mark a test passed merely because it was written. Preserve negative results.


### P0 audit update
Source inspection confirmed extract_facts(document_id, text), Fact attributes, edge_record keys, key(label), evaluate_connection keyword arguments and nested channel receipt fields. Tensor evaluator expects shape (PSMTensorContract.TOTAL_DIM,) with finite non-header values; enabled heads and thresholds are explicit. Actual encoder output remains unverified.
Commit e81a8a4: filter unauthorized rows before size accounting, preventing excluded chunks from triggering snapshot limits. Changed src/cpu_llm/research_multihop.py. No runtime tests executed. Next: verify original and new tests, add scope/resource regression tests, audit actual encoder output. P0 remains open until runtime validation.


### P0 remote execution attempt
Commit 9d304d5: added .github/workflows/research-multihop.yml, branch-only push trigger and manual dispatch, read-only permissions, Python 3.11, CPU torch and declared package dependencies, 25-minute timeout. Test command: python -m pytest -o addopts='' -q tests/test_inference.py tests/test_research_multihop.py.
Initial Actions lookup for this push returned zero runs; execution is not confirmed. Check Actions before interpreting results. No test passes claimed.
Correction to earlier pilot ledger: only the simplified transitive closure execution is independently evidenced in the chat tool record. Other reported graph/TF-IDF pilot numbers and file creation are unverified until artifacts are recovered or experiments reproduced; do not cite them as measured results.


### P0 verified remote regression result
Run https://github.com/insightitsGit/cpullm/actions/runs/48722338175, job 149771547528, tested commit 9d304d5c7c2014a9b25b1db9f7f991c9039cd41f. GitHub reports success; retrieved job log explicitly reports "18 passed in 2.74s" for tests/test_inference.py and tests/test_research_multihop.py. Python 3.11.18, CPU torch installation, cpu-llm 1.17.0, vectorprism 0.1.3. No PostgreSQL service configured. This validates the targeted regression command, not the full suite, learned encoder execution, or real-world retrieval performance. Remaining P0: explicit resource tests, archive/reproduce pilots, encoder audit. Next: matched-budget synthetic benchmark using actual engine on Actions.


### Actual-engine benchmark results
Commits 71b935e/a70f467 added scaling; d4107f7/742d004 added matched TF-IDF diagnostic. Runs 48723051649 and 48723209573 completed successfully. Raw 54 scaling and 40 retrieval trials from run 48723209573 archived in output/ai-discovery/long-context-multihop/benchmark-run-48723209573.json (98ddada).
Scaling: original entailed 9/18, graph and symbolic 12/18 each. At 5 edges/100 distractors median original 19.35ms, graph 2.21ms, symbolic 5.48ms. At 10/500 original budget exhausted, graph and symbolic entailed all three. At 20 edges all methods exhausted budget despite complete selected evidence; graph retained 20/10000 documents at largest setting. Original recall measures input availability, not evidence actually processed. Matched TF-IDF and graph both 100% recall and 15/20 entailed; all 20-edge trials exhausted budget. No retrieval superiority demonstrated. TF-IDF synthetic corpus is easy and confounded by shared tokens/ID tie order. Next isolate closure operation cap with oracle evidence and develop goal-directed proof search preserving conflict and receipt semantics; strengthen retrieval controls with matched lexical distractors and randomized IDs. Timing varies by runner; no production or real dataset claims.


## Persistent memory and inference follow-up
See dynamic-relational-memory.md and indexed-inference-implementation-plan.md for verified results and limitations. Run 48724868648 archived d30a409; run 48724993198 archived 432457a. Goal run 48726048103 pending. No production integration or real-world benchmark yet.

# Long-context reasoning research: status and next steps
## Objective
Evaluate whether persistent relational retrieval and bounded deterministic proofs improve long-context multi-hop reasoning. Research branch only; no production changes.
## Verified results
- Run 48724868648: persistent retrieval plus inference at 9990 synthetic documents, 290.46 ms request-local versus 10.86 ms persistent, 26.75x; ten required edges, disconnected distractors, five repeats.
- Run 48726413754: 29 tests passed; ordering chains up to 256 edges, 511 proof states, 31.17 ms; theoretical exhaustive closure 32896 states, 98.45% reduction. Existing caps unchanged.
- Integrated 200-edge query 23.65 ms uncached, 48.33 ms cache creation, 0.639 ms cache hit (37x). Single observations, not latency distributions.
- Run 48726698026: 28 passed, one failed due to reverse-only verdict expectation. Existing engine requires explicit negative target for contradiction. Preserve policy; do not silently change semantics.
- Run 48726972062: 30 tests passed including adversarial cases, scope, receipt tampering and order invariance.
## Architecture
Persistent SQLite source/edge store, indexed endpoint traversal, bounded goal-directed ordering proofs, independent proof verification, strategy-specific receipt replay, revision/scope/strategy keyed cache. Tenant-wide invalidation. Existing production route unchanged.
## Limitations
Synthetic ordering chains only; no demonstrated dense RAG superiority, no learned VectorPrism ranking, no physical dynamic chunk partitioning, no PostgreSQL integration, no general natural-language benchmark. Exact normalized entity labels; extraction is limited. Reverse-only contradiction policy remains open.
## Next steps and gates
1. Extend goal-directed proofs to pure taxonomy transitivity, preserving source and verifier semantics; compare exhaustive parity on small graphs and long chains under unchanged caps.
2. Generalize mixed membership, requirements and physical location rules with explicit goal decomposition; preserve conflicts and resource caps.
3. Adversarial graphs and repeated timing measurements; compare against original and indexed strategies.
4. Held-out HotpotQA, MuSiQue and 2WikiMultiHopQA: report extraction coverage, complete evidence recall, answer accuracy, proof validity, abstention and latency; oracle evidence and matched retrieval baselines.
5. Dynamic physical chunks, learned channels and production integration only after evidence gates.
All failed runs retained. No claim of solving general long-context reasoning.

## Follow-up results
Run 48728085174: 31 passed; taxonomy 256 edges, 511 states, 22.80ms; 100-edge timing outlier 48.18ms. Archive 5d78430. Run 48728757004: 32 passed; mixed membership/taxonomy 256 edges, 511 states, 25.11ms. Archive 8e4b0b9. Single timings, synthetic data. Universal possession and requirement goal decomposition implemented 64dd424; validation pending. Cache strategy key versioning and proof-choice equivalence remain open. No natural-language benchmark yet.

Run 48729530286: 33 passed, all 12 universal cases entailed and verified; 256 source edges, 511 states, possession 15.03ms, requirements 14.92ms. Archive f24802c. Mechanism and process document added d1bf0f6. Physical goal prototype 829137f and scaling tests pending CI. No production integration.

## Return to original objective
Spatial extension checkpoint: run 48738531707, 45 tests passed, archive b8131af. 120/120 randomized differential graph verdicts matched original engine (run 48731568889). Spatial mechanisms remain experimental and separate from production. Next: frozen controlled and open-domain multi-hop benchmark, see docs/research/long-context-return-plan.md. No real-world retrieval superiority established yet.

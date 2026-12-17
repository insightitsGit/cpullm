# Dynamic relational memory
## Purpose
Persist extracted source relationships at ingestion, rather than rebuilding the graph for each query. Avoid quadratic materialization of all transitive consequences. Existing knowledge graph and inference modules remain authoritative for extraction and verification.
## Storage
SQLite prototype: tenant-local source rows, versioned source text, normalized directed predicates, source references, indexes on subject and object. Logical relational chunks are connected neighborhoods, dynamically expanded by indexed traversal; physical partitioning and learned entity resolution are later work. Store negative edges too. Atomic replacement/deletion removes stale edges. Cache only verified deductions, keyed by snapshot and scope; invalidate on any mutation initially.
## Query
Traverse authorized relation-family neighborhoods from both endpoints, select source rows, invoke existing deterministic inference. This first prototype is not goal-directed proof search and retains its state limits. Do not treat subset receipts as global completeness. Scope filtering precedes traversal. No production integration or PostgreSQL migration yet.
## Acceptance
Test incremental bridge insertion, replacement/deletion, tenant isolation, negative evidence, persistence across reopen, parity with graph-assisted inference, and repeated-query timing. Measure ingestion, storage and query costs separately. Later add physical chunk split/merge, dependency-aware cache, goal-directed proofs, VectorPrism integration and PostgreSQL adapter. No novelty or real-world performance claim before validation.


## Verified results
Run 48724868648: 25 tests passed. Median request-local versus persistent latency (ms): 110 rows 13.45/10.69; 1010 rows 36.34/10.72; 9990 rows 290.46/10.86 (26.75x). Five repetitions, ten required edges, disconnected synthetic distractors. Ingestion 102/987/8760 ms; storage 53248/253952/2183168 bytes. Archive memory-run-48724868648.json, commit d30a409.
Run 48724993198: 26 tests passed including cache consistency. Cache timing not measured. Cache is trusted local storage, not a tamper-resistant proof store; whole-tenant invalidation, no dependency-level invalidation.
Next: strategy-specific goal receipt replay, integrate goal strategy opt-in, benchmark cache latency and long chains. Goal workflow 48726048103 pending.

## Integrated results
Run 48726413754: 29 tests passed. Goal chains 10/20/25/50/100/200/256 all entailed, 19/39/49/99/199/399/511 states. At 256 edges 31.17ms. Integrated 20/50/100/200-edge uncached ms 1.76/4.16/9.38/23.65; cache creation 3.98/8.75/18.37/48.33; hits .131/.200/.343/.639. Single measurements per chain, synthetic ordering only, no general multi-hop claim. Archives 12a6105 and d0471b2. Next: adversarial branching and cycles, scope and receipt tampering, then held-out natural text. No physical chunk partitioning yet.

## Adversarial gate
Run 48726698026: 28 passed, one failed; archive commit 6a91866. Reverse-only ordering proof returned INSUFFICIENT_SUPPORT rather than expected CONTRADICTED_BY_RULES. Inspection of _deduce_prepared confirms original policy requires explicit negative target for contradiction; reverse is included in proof and conflict checks but not the contradicted verdict branch. Preserve existing policy in parity tests; separately review whether asymmetric reverse should entail negation, with explicit rule and verifier changes. Added explicit negative target case. Rerun pending. Do not claim adversarial gate passed yet.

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

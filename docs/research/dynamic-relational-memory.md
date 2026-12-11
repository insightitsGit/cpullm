# Dynamic relational memory
## Purpose
Persist extracted source relationships at ingestion, rather than rebuilding the graph for each query. Avoid quadratic materialization of all transitive consequences. Existing knowledge graph and inference modules remain authoritative for extraction and verification.
## Storage
SQLite prototype: tenant-local source rows, versioned source text, normalized directed predicates, source references, indexes on subject and object. Logical relational chunks are connected neighborhoods, dynamically expanded by indexed traversal; physical partitioning and learned entity resolution are later work. Store negative edges too. Atomic replacement/deletion removes stale edges. Cache only verified deductions, keyed by snapshot and scope; invalidate on any mutation initially.
## Query
Traverse authorized relation-family neighborhoods from both endpoints, select source rows, invoke existing deterministic inference. This first prototype is not goal-directed proof search and retains its state limits. Do not treat subset receipts as global completeness. Scope filtering precedes traversal. No production integration or PostgreSQL migration yet.
## Acceptance
Test incremental bridge insertion, replacement/deletion, tenant isolation, negative evidence, persistence across reopen, parity with graph-assisted inference, and repeated-query timing. Measure ingestion, storage and query costs separately. Later add physical chunk split/merge, dependency-aware cache, goal-directed proofs, VectorPrism integration and PostgreSQL adapter. No novelty or real-world performance claim before validation.

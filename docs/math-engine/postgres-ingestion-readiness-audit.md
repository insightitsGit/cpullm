# Mathematical Knowledge Ingestion: PostgreSQL Readiness Audit

Date: 2026-12-30
Branch: `research/mathematical-problems-engine-design`

## Executive finding

**The mathematical knowledge base has not been demonstrated to be ingested into PostgreSQL. Do not describe it as fully connected or database-ready yet.**

The branch contains mathematical knowledge assets and a general VectorPrism PostgreSQL ingestion path, but the checked-in default ingestion command does not load the mathematical KB into that path. The PostgreSQL database itself is not reachable through the GitHub repository connection, so no live row counts, source inventory, or retrieval tests can be claimed from this audit.

## Evidence from the branch

1. `src/cpu_llm/data/derive_kb_openstax_1e.json` contains the structured OpenStax-derived Derive KB. It is loaded by `src/cpu_llm/derive_kb.py`; the loader attaches curated representations in application memory. This is not evidence that these structured entries are persisted in PostgreSQL.
2. `src/cpu_llm/ingest.py` exposes default WikiText, AI-primer, and finance ingestion. Its command-line options do not include the mathematical JSON KB, the math relations primer, or the ECDSA mathematical collection.
3. `src/cpu_llm/retrieval.py` provides a pgvector-backed index and `save_chunks` / `save_catalog_chunks` methods. These can persist text chunks and vectors when configured with a working PostgreSQL DSN.
4. `src/cpu_llm/pipeline.py` exposes `catalog_chunks`, which writes vectors and also updates graph/taxonomy/resonance structures. Those additional stores have their own persistence and recovery characteristics; PostgreSQL vector persistence alone does not prove that all knowledge relationships are durably connected.
5. `docs/development-database.md` documents a local Docker Compose PostgreSQL/pgvector setup at port 5433. It explicitly notes that database readiness does not ingest knowledge.
6. The checked-in `KnowledgeGraph` implementation in `src/cpu_llm/knowledge_graph.py` uses SQLite. It must not be conflated with the pgvector PostgreSQL store.

## What is missing

- A dedicated math-KB ingestion entry point that loads all approved mathematical sources.
- Stable document/chunk identifiers and an explicit source manifest.
- Preservation of structured fields: entry kind, formula, assumptions, conditions, source citation, licence, and verification status.
- A clear persistence strategy for structured theorem/definition/relation records, not just their prose rendered as chunks.
- Idempotent replacement and deletion semantics for math-source updates.
- A reconciliation report comparing source records with stored PostgreSQL rows and related graph/taxonomy state.
- End-to-end retrieval tests against a real PostgreSQL instance, including source attribution and mathematical condition retrieval.
- A proof that the relevant non-vector graph/relationship data is durable and tenant-scoped.

## Required ingestion design

Use two linked representations:

### A. Searchable evidence chunks

Convert each approved source record into a deterministic, human-readable chunk. Include its stable entry ID, concept, formal statement, assumptions, conditions, source section, licence, and verification label. Use stable IDs with a dedicated prefix such as `mathkb-openstax-1e-<entry-id>`. Store these through the existing VectorPrism/Prism catalog path, not by bypassing its encoder or tenant boundaries.

The mathematical design document itself may be ingested as a design/reference source, but it must not be mistaken for mathematical content or treated as proof-bearing knowledge.

### B. Canonical structured records

Keep structured mathematical records in a typed relational schema or another explicitly supported durable store. Store formulas and assumptions as data, not merely as embedded prose. Link each record to its source chunk ID and provenance. Use foreign keys and uniqueness constraints so updates do not create duplicate concepts or orphaned citations.

The current Derive JSON can remain the version-controlled source until a tested importer and reconciliation path exist. Do not delete or replace it during migration.

## Safe implementation sequence

1. Confirm the target PostgreSQL instance and DSN through the user's configured local environment. Never commit credentials or place them in logs.
2. Add a math ingestion adapter that parses the current JSON and other approved math sources, validates required fields, and produces stable chunk IDs plus canonical structured records.
3. Run a dry-run first. Report source counts by kind, missing provenance, invalid formulas, duplicate IDs, and planned inserts/updates/deletes.
4. Ingest into an isolated math namespace/source prefix. Do not overwrite general corpus rows or another tenant's data.
5. Reconcile expected versus stored counts and verify source metadata round-trips.
6. Run retrieval tests for representative definitions, identities, assumptions, exceptions, and multi-hop relationships.
7. Test repeat ingestion for idempotency and source replacement for rollback safety.
8. Only then report the mathematical KB as connected to PostgreSQL.

## Acceptance criteria

A successful ingestion report must include:

- Database identity without exposing credentials.
- Schema/migration version.
- Source manifest and source checksums.
- Counts read, validated, inserted, updated, skipped, and rejected, broken down by entry kind.
- Vector chunk count and canonical structured-record count.
- Missing or invalid provenance count.
- Duplicate and orphan counts.
- Retrieval checks with expected source IDs and conditions.
- Idempotency result from a second run.
- Confirmation that no other source prefix or tenant was modified.

Until these checks are run against the actual database, the status remains **implementation gap / live database unverified**.

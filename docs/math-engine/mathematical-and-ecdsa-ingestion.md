# Mathematical and ECDSA knowledge ingestion

The dedicated command is `cpu-llm-ingest-math` (or
`python -m cpu_llm.math_ingest`). It ingests the version-controlled mathematical
and ECDSA sources into a separate PostgreSQL/pgvector namespace. It does not
overwrite the default appliance corpus.

## Included sources

- The OpenStax-derived structured Derive KB, converted into stable, provenance-bearing records by the dedicated
  mathematical ingestion adapter, plus explicitly labelled maintainer-curated
  representations.
- The mathematical relations primer.
- ECDSA descriptive facts and mathematical facts from
  `tools/research/ecdsa/facts.json` and `facts_math.json`.
- The ECDSA mathematical concept/verification report and research report.

The current repository includes 82 ECDSA descriptive fact records and 42
ECDSA mathematical fact records. The ingestion command reads the files at run
time and reports actual counts rather than relying on these documented totals.

## Run safely

First run a local dry-run from the repository root:

```sh
python -m cpu_llm.math_ingest --dry-run
```

Then configure the DSN without committing it:

```sh
export VECTORPRISM_PG_DSN='postgresql://USER:PASSWORD@HOST:PORT/DATABASE'
cpu-llm-ingest-math --namespace mathematical-knowledge
```

On PowerShell:

```powershell
$env:VECTORPRISM_PG_DSN = "postgresql://USER:PASSWORD@HOST:PORT/DATABASE"
cpu-llm-ingest-math --namespace mathematical-knowledge
```

The command uses stable source document names and the existing `Appliance.ingest`
path with `consolidate="end"` and `validate="report"`. Re-running replaces
the same source documents instead of intentionally appending a second copy.
The namespace isolates this work from the default corpus.

## Retrieval and graph boundary

Ingestion writes the searchable text chunks and VectorPrism embeddings to
PostgreSQL/pgvector. The existing `Appliance.catalog_chunks` path also
rebuilds the source-backed `KnowledgeGraph` sidecar in the appliance's local
state directory. That graph is SQLite-backed, not a normalized PostgreSQL
theorem or relation schema. In deployment, the state directory must therefore
be persisted alongside the pgvector namespace if graph retrieval is expected
to survive process or host replacement.

The graph extractor intentionally accepts a bounded set of explicit affirmative
sentence patterns. It preserves the exact source sentence and document ID;
graph paths are evidence-discovery hints, not proofs. Statements outside the
supported grammar (for example, some "requires" and "produces" constructions)
are not silently converted into graph facts. Improving that coverage requires
separate parser design and adversarial tests, not weakening the extraction
boundary.

The ECDSA corpus is research and explanatory knowledge, not a complete formal
cryptographic specification. It contains statements about curve arithmetic,
fields, groups, key generation, signing, verification, nonce failure modes,
lattice methods, and classical/quantum attacks. Do not promote every sentence
to a theorem or treat research hypotheses as verified facts. The existing
verification receipt covers seven specific arithmetic/algebra checks; it is
not proof of every ECDSA claim.

## Acceptance checks

The branch workflow now checks four distinct layers:

1. Deterministic math and existing graph regressions.
2. Corpus-to-graph retrieval with exact source sentence and stable document ID.
3. PostgreSQL/pgvector retrieval of the ingested math source chunks, plus
   retrieval through the persisted graph sidecar.
4. Repeat ingestion followed by the same retrieval checks, to catch stale or
   duplicate graph facts as well as chunk-count drift.

The PostgreSQL service in GitHub Actions is disposable. A passing CI run proves
the pipeline against that test database; it does not provision or validate the
user's long-lived production database.

The next acceptance expansion should add query probes for the curve equation,
field prime, group order, public-key derivation, signing and verification
equations, nonce reuse, biased/partial nonce leakage, HNP, and mitigations.
Each probe should state whether it expects a direct source chunk, a graph path,
or a deterministic mathematical verification result. Keep those evidence
classes separate.


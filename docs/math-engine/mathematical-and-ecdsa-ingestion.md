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

## Important boundary

This first ingestion adapter persists searchable text chunks and their
VectorPrism embeddings through the existing pgvector pipeline. It does **not**
yet create a separate normalized PostgreSQL theorem/definition/relation schema.
Structured JSON remains the version-controlled source of truth, while the
ingested chunks preserve source IDs and provenance text for retrieval.

The ECDSA corpus is research and explanatory knowledge, not a complete formal
cryptographic specification. It contains statements about curve arithmetic,
fields, groups, key generation, signing, verification, nonce failure modes,
lattice methods, and classical/quantum attacks. Do not promote every sentence
to a theorem or treat research hypotheses as verified facts. The existing
verification receipt covers seven specific arithmetic/algebra checks; it is
not proof of every ECDSA claim.

## Required post-ingestion checks

- Compare the command's source and stored chunk counts.
- Run retrieval probes for the ECDSA definition, curve equation, field prime,
  group order, public-key derivation, signing equation, verification equation,
  nonce reuse, biased/partial nonce leakage, HNP, and mitigations.
- Confirm returned chunks preserve the stable source identifiers and provenance.
- Run the command a second time and confirm the stored count remains stable.
- Inspect namespace isolation and confirm no other tenant or source prefix changed.

A successful local dry-run is not evidence of a successful PostgreSQL write.
The command must complete against the user's actual database before the KB can
be reported as ingested.

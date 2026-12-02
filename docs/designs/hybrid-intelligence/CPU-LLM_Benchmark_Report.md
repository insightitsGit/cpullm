# CPU-LLM Compound Intelligence: Benchmark Report

Reproduce with:

```bash
python tools/benchmarks/compound_benchmark.py            # sections A-C, CPU only, no database
python tools/benchmarks/compound_benchmark.py --live     # adds section D (needs VECTORPRISM_PG_DSN + encoder cache)
```

Raw results: [benchmarks/compound-benchmark-results.json](benchmarks/compound-benchmark-results.json)
(schema `compound-benchmark-v1`; Python 3.13, CPU only).

## 1. What was and was not measured

The handoff asks for six configurations:

| # | Configuration | Run? |
|---|---|---|
| 1 | CPU-LLM only (legacy path and orchestrated path) | **Yes** (sections A, D) |
| 2 | External LLM only | **No**: no provider credentials or approved spend in this environment |
| 3 | CPU judge over an external LLM | **Partly**: the CPU verifier was measured on a *scripted* provider (section C); no real model |
| 4 | LLM judge over CPU output | **No** |
| 5 | Mutual / cross-critique / collaborative | **No** (code paths are covered by unit tests with scripted providers only) |
| 6 | CPU Discovery Synthesis (Designs 03-05) | **Yes** (sections A, B) |

**No claim of superiority over external LLMs is made.** Configurations 2-5 need real GPT, Claude and Gemini keys and
an approved spend limit (escalation 2 in the Roadmap). Nothing here measures expert-rated usefulness; that needs
blinded domain reviewers. All corpora are small frozen fixtures written for this benchmark, so the numbers show
behaviour, not general quality.

## 2. Section A: Discovery on frozen corpora

Configurations: Frontier alone, Invention alone, Frontier + Invention (union of both outputs), and CPU Discovery
Synthesis (seeded by the same Frontier and Invention outputs). Every configuration reads the same snapshot. Every
candidate goes through the same post-hoc gate (relation index and claim verifier).

| Corpus (docs) | Config | Distinct hypotheses | Incremental vs union | Corpus-novel | Exact premise quotes | Contradicted | Time |
|---|---|---|---|---|---|---|---|
| energy (5) | Frontier | 3 | - | 1 | 1.00 | 0 | 5 ms |
| | Invention | 0 | - | 0 | n/a | 0 | 1 ms |
| | Frontier + Invention | 3 | - | 1 | 1.00 | 0 | 6 ms |
| | **Synthesis** | **9** | **6** | **7** | 1.00 | 0 | 20 ms |
| solar (3) | Frontier | 5 | - | 3 | 1.00 | 0 | 2 ms |
| | Invention | 0 | - | 0 | n/a | 0 | 1 ms |
| | Frontier + Invention | 5 | - | 3 | 1.00 | 0 | 3 ms |
| | **Synthesis** | **12** | **7** | **7** | 1.00 | 0 | 23 ms |
| trap (3) | Frontier | 1 | - | 0 | 1.00 | 0 | 1 ms |
| | Invention | 0 | - | 0 | n/a | 0 | <1 ms |
| | Frontier + Invention | 1 | - | 0 | 1.00 | 0 | 1 ms |
| | **Synthesis** | 1 | 0 | 0 | 1.00 | 0 | 3 ms |
| ops (5) | Frontier | 0 | - | 0 | n/a | 0 | 1 ms |
| | Invention | 1 | - | 1 | 1.00 | 0 | 1 ms |
| | Frontier + Invention | 1 | - | 1 | 1.00 | 0 | 2 ms |
| | **Synthesis** | 1 | 0 | 1 | 1.00 | 0 | 2 ms |

Synthesis was deterministic on every corpus (identical output over three repeats). It stopped with
`converged` within at most 3 generations. Duplicate rate was 0 in every configuration.

**Reading.**
- On the two causal-chain corpora (energy, solar), Synthesis returned 2-3x more distinct, gate-passing hypotheses
  than Frontier + Invention, with every premise an exact source quote and no contradicted output. This comes from
  the `extend` and `recombine` operators composing longer chains. Their scores are lower than the seeds' (longer
  chains carry more uncertainty). These are still **unverified hypotheses**: "corpus-novel" means only that the
  inspected corpus states no explicit claim with that subject, relation and object (ADR-015).
- **trap** contains negations ("Lubrication does not reduce seal leakage") placed to bait sign errors. Synthesis
  added nothing and produced no contradicted hypothesis. This is the intended safe behaviour.
- **ops** is an entity/attribute corpus that the Invention extractor can read; Frontier finds nothing on it.
  Synthesis keeps the single Invention candidate and adds nothing. Its operators work on relation chains, not on
  entity-attribute prototypes. This is a known limitation.
- Invention returned nothing on the three causal corpora: its extractor needs `uses`/`stores` patterns.

## 3. Section B: Adaptive Discovery Bridge

| Query (corpus) | Expected | Original diagnosis | Recovered |
|---|---|---|---|
| cooler water (energy) | repairable | lexical_mismatch | yes |
| electrical prices (energy) | repairable | lexical_mismatch | yes |
| heat reusing (energy) | repairable | lexical_mismatch | yes |
| chips energy (energy) | repairable | lexical_mismatch | yes |
| collected areas (solar) | repairable | incompatible_relations | yes |
| satellite interferences (solar) | repairable | incompatible_relations | yes |
| bearings wearing (trap) | repairable | lexical_mismatch | **no** |
| photosynthesis enzymes (energy) | absent | missing_coverage | no (source request) |
| protein folding kinetics (solar) | absent | missing_coverage | no (source request) |
| mortgage interest rates (trap) | absent | missing_coverage | no (source request) |

- Recovery on repairable queries: **6/7 = 0.857**.
- False recovery on absent topics: **0/3**. All three ended in a source request instead.
- No external planner was used. All repairs came from the deterministic, vocabulary-bound strategies.

**Correction to an earlier draft:** the case "cryogenic receiver noises" was removed. It is already `adequate`
without repair, so it could not measure recovery. "bearings wearing" stays in as a real miss: the double
inflection is not repaired by the current stemmer.

## 4. Section C: CPU-as-judge on a scripted provider

Twelve labelled claims were returned by a scripted (non-model) provider: supported facts, a reversed direction, a
wrong sign, a negation flip, an invented percentage, an unsupported claim, a hedged claim, and true and false
arithmetic.

| Metric | Value |
|---|---|
| Publication precision (published claims that are actually supported/true) | 1.00 |
| Publication recall (supported/true claims that were published) | 1.00 |
| Unsafe publications | 0 |

**Limitation found.** "Battery storage increases grid congestion" (the source says *reduces*) was classified
`partially_supported` rather than `contradicted`. It was correctly **not published**, but the user is not told that
the source says the opposite. The lexical verifier does not detect antonymous verbs. The synthesis gate does catch
this through the relation index (sign check), so discovery output is not affected. A relation-aware verifier is
listed as follow-up work.

## 5. Section D: Live appliance (PostgreSQL + pgvector + encoder)

Legacy `ask` vs `ask(..., orchestration=True)` on the same ingested fixtures:

| Question | Legacy ms | Orchestrated ms | Same status | Same text |
|---|---|---|---|---|
| What is the Aster? | 66.7 | 61.6 | yes | yes |
| What does Helios measure? | 66.7 | 68.9 | yes | yes |
| What limits telescope sensitivity? | 62.3 | 121.5 | yes | yes |
| How many scientists does the Aster carry? | 66.5 | 133.4 | yes | yes |
| compound: fact + math (`core.answer` + `symbolic.math`) | - | 358.5 | `answered` | - |

Single runs, so timings carry noise of a few ms.

- **Parity:** 4/4 questions return identical status and text.
- **Overhead:** about ±5 ms when the first answer is adequate. When the first answer is `insufficient_evidence` or
  `unsupported`, the orchestrator runs one deep-retrieval follow-up (`core.answer.deep`, ADR-007). That costs a
  second encoder pass and query, about +55-70 ms. On these two questions the follow-up did not change the answer,
  so the cost bought nothing here. The follow-up is bounded to one round and costs nothing when the first answer is
  adequate. Skipping it when a deeper search cannot change the outcome is listed as follow-up work.

## 6. Conclusions supported by this evidence

1. On small causal-chain corpora, CPU Discovery Synthesis produces more distinct, exactly cited, non-contradicted
   hypotheses than Frontier and Invention combined, deterministically and in tens of milliseconds. Whether these
   hypotheses are *useful* has not been measured.
2. The bridge repairs lexical and relation-shape mismatches without inventing coverage for absent topics.
3. The CPU publication gate did not publish an unsupported or false claim on the scripted set. It under-reports
   one kind of contradiction (antonymous verbs).
4. Orchestration keeps legacy answers unchanged. Its overhead is near zero except for the bounded deep-retrieval
   follow-up.

Nothing here compares CPU-LLM with external LLMs. That comparison is pending owner-provided credentials.

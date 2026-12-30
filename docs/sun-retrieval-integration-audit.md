# SUN retrieval integration: architecture audit and shadow prototype specification

Status: design and audit only. No live pipeline behavior is changed by this document.
Target branch: `research/sun-main-integration`

## 1. Objective

Make SUN a practical semantic intelligence service consumed by CPULLM, beginning with retrieval. The objective is not to replace VectorPrism, PrismResonance, the six channel readers, or the existing planner. It is to improve the quality and coverage of evidence candidates supplied to those components, with measurable gains and unchanged source-scope and evidence guarantees.

The first milestone is a read-only retrieval projection and a paired evaluation. It must not activate nodes, change the answer, write to any index, or weaken any existing retrieval filter.

## 2. Current pipeline findings

### Request lifecycle

The public `Appliance.ask()` path delegates ordinary requests to `_ask_single()`. Before graph retrieval, the current path:

1. Resolves caller context and rejects an empty or unauthorized source scope.
2. Checks the raw prompt with PrismGuard. A blocked request returns before retrieval.
3. Builds the response plan and runs PromptInterpreter normalization.
4. Runs clarification and reference-session resolution; either can return early.
5. Establishes the resolved query and per-turn state before graph execution.

This means a future SUN interpretation must not run before the raw guard or bypass early clarification/reference handling. The appropriate initial observation point is after the prompt has been admitted and resolved, with the original and resolved prompt identities retained for diagnostics. A later adapter may feed retrieval only after this sequencing is proven in tests.

### Existing retrieval

The graph's `_retrieve()` stage currently:

- Encodes one query into `z_query` (1024-d) and reuses that tensor for the dense search and later channel reads.
- Calls `VectorPrismIndex.intent_for()`, which delegates to `route_prompt()`. That already includes query dictionary interpretation, relation-pattern extraction, optional foundation interpretation, and six channel intent signals.
- Retrieves a dense shortlist using `search()` or `search_allowed()`.
- Optionally adds dictionary/foundation variants and explicit retrieval hints.
- Adds named-article leads, tagged/resonance paragraphs, graph paragraphs, and missing-attribute candidates.
- Applies source filtering and channel-based ranking before returning passages.

The scoped path is important: `search_allowed()` pushes the allowed-source predicate into the database query, and `keep_allowed()` is applied again after candidate expansion. Historical `as_of` requests intentionally avoid current-row legacy expansion helpers.

### Existing channel readers

The six channel readers consume the same retrieved shortlist. They do not independently search the whole index. They inspect:

- Dense cosine similarity.
- Stored propositions.
- Words unique to one passage.
- Poincaré distance.
- Shared names.
- Explicit cause statements.

The channel code itself states that the trained dense core is the meaningful trained rank and that disabled heads must not be used as trained ranking signals. SUN must not reinterpret channel availability or claim untrained channel slices provide semantic evidence.

### Existing semantic capabilities

There is already semantic behavior in the current pipeline:

- `prompt_intent.py` extracts a bounded set of typed relations/entities for supported question forms and uses them in channel selection and ranking.
- Query dictionary and optional semantic-foundation profiles can provide canonical queries and variants.
- Attribute search, graph evidence, relation context, and PrismResonance already extend candidate discovery and ranking.
- `semantic_understanding_node.py` is a separate post-engine shadow specialist with strict eligibility and receipt validation. It is not the pre-retrieval semantic compiler and must remain separate.

SUN's retrieval adapter must reuse these contracts rather than duplicate or compete with them.

## 3. Current gap and feasibility

The current `semantic-request-ir-v1` is a useful deterministic request-intent scaffold, but it is not yet a sufficient retrieval query representation.

It currently records operations, polarity, modality, textual condition/exception/temporal cues, capability mentions, unresolved-reference strings, basic entity mentions, relation cue strings, and simple task dependencies.

It does **not** yet reliably represent:

- Typed subject/predicate/object relation triples.
- Entity identity, aliases, coreference bindings, or entity roles.
- Relation direction and argument binding.
- Scoped negation, quantifier scope, nested condition trees, or temporal intervals.
- Evidence targets such as supporting, contradicting, causal, or comparative evidence with explicit provenance requirements.

The current entity extractor is a simple capitalized-phrase pattern, and relation extraction stores cue words rather than grounded relation structures. These are not safe inputs for query rewriting or source filtering. Do not treat them as production semantic facts.

Also, the existing `prompt_intent.requested` already extracts a limited relation request. The first SUN adapter must compare against and reuse this result, not silently create a second conflicting relation parser.

## 4. Proposed integration contract

Introduce a separate, versioned projection:

`sun-retrieval-projection-v1`

It is a consumer-specific, immutable, read-only view derived from a validated SUN semantic IR plus existing resolved request context. It is not a new source of authority.

Required fields:

- `schema`: fixed version identifier.
- `request_sha256`: hash binding to the exact resolved request.
- `status`: `ready`, `partial`, or `abstain`.
- `targets`: zero or more typed entity/relation targets. A relation target requires explicit subject, predicate, object/direction, and extraction provenance; unknown slots remain unknown rather than guessed.
- `query_variants`: deterministic text variants, each with a reason and the exact IR fields used to derive it.
- `evidence_intents`: supported, contradicting, causal, comparative, or descriptive, only where explicitly grounded in the request.
- `constraints`: diagnostic-only request constraints. Caller ACL, tenant, time validity, strict-evidence, and guard policies are never sourced from SUN.
- `abstention_reasons`: explicit reasons for unsupported or ambiguous projections.

The projection must not contain database predicates or permission grants. It cannot broaden `allowed_sources`, change `as_of`, alter tenant identity, override PrismGuard, change retrieval budgets, or mark evidence as proven.

### Consumer behavior

The first adapter is shadow-only:

1. Read the already validated request IR and existing prompt-intent result.
2. Produce a projection only when all required semantic slots are explicit and validated.
3. Record what additional retrieval candidates would have been requested.
4. In a separate offline/benchmark harness, run those candidate queries through the same existing `search()` / `search_allowed()` API, using the same `allowed` and `as_of` inputs.
5. Apply `keep_allowed()` to every merged candidate set.
6. Merge candidate lists deterministically, deduplicate by document ID, and retain each candidate's query provenance and original rank.
7. Do not feed shadow candidates to the production graph until the evaluation gate is met.

No direct SQL, no new embedding/index writes, no arbitrary source lookups, and no new external service calls are permitted.

## 5. Evaluation design

Use paired runs over the same frozen knowledge base, query set, model/checkpoint, source scopes, and timestamps.

### Arms

- **A — Baseline:** current `_retrieve()` behavior, unchanged.
- **B — SUN projection shadow:** compile and emit the projection, but do not alter production candidate selection.
- **C — Offline SUN retrieval simulation:** execute only deterministic projection-derived query variants through existing scoped retrieval APIs in the benchmark harness, then merge candidates offline. No graph execution and no answer changes.

Compare A and C for retrieval quality. Evaluate B separately for semantic projection correctness.

### Dataset

Start by auditing the existing 69-case routing pilot for retrieval suitability. It is not automatically a retrieval benchmark. Build a separate retrieval evaluation set with:
- Questions whose relevant evidence passages are explicitly labeled.
- Entity, relation, causal, comparative, and multi-hop cases.
- Negation, ambiguity, quotation, conditional, and temporal cases.
- Named-source and multi-source cases.
- Scoped and historical requests.
- Hard negatives and contradictory evidence.

Split by topic/source family, not random paraphrase, to prevent near-duplicate leakage. Double-annotate held-out relevance judgments and adjudicate disagreements. Freeze corpus, labels, and hashes before final evaluation.

### Metrics

Report per-case results and aggregate metrics:
- Recall@K and hit rate@K.
- MRR and nDCG@K.
- Evidence precision and false candidate rate.
- Relation-target accuracy and unsupported-projection/abstention rate.
- Coverage by request type and ambiguity class.
- Median and p95 retrieval latency; query-encoding and database-call counts.
- Source-scope violations (must be zero).
- Historical validity violations (must be zero).
- Determinism/repeat mismatch rate (must be zero for deterministic projection and merge).

Keep raw counts and confidence intervals alongside percentages. Audit every false positive and missed relevant passage.

## 6. Safety and compatibility invariants

The following are non-negotiable:

- PrismGuard remains before SUN and retrieval.
- Clarification and reference resolution remain authoritative.
- Caller tenant, `allowed_sources`, and `as_of` come only from trusted existing context.
- Every candidate query uses `search_allowed()` when scoped; every merge is re-filtered with `keep_allowed()`.
- Historical requests do not use current-row-only expansion helpers.
- No SUN field can grant access, alter strict-evidence policy, activate a graph node, or authorize a specialist.
- No index, graph, taxonomy, resonance, or source writes.
- No SUN result is treated as source evidence or proof.
- On malformed IR, ambiguity, unsupported structure, timeout, or projection failure, abstain and retain baseline behavior.
- Existing six-channel contracts and post-engine SUN receipts remain unchanged.

## 7. Implementation sequence

### Phase 0 — Audit (this document)

Confirm interfaces, ordering, existing semantic overlap, and safety boundaries. No runtime change.

### Phase 1 — Projection contract and unit tests

Implement the projection schema and pure deterministic projection function. Add tests for:
- Explicit supported relation target.
- Unsupported/underspecified relation abstention.
- Negation and conditional scope preservation.
- Quoted/fenced capability or relation text exclusion.
- Request hash binding and deterministic serialization.
- No authority-bearing fields.
- Existing prompt-intent agreement and disagreement handling.

### Phase 2 — Offline retrieval simulation

Add a benchmark-only adapter that calls existing scoped retrieval APIs. Test deduplication, deterministic fusion, source filtering, historical filtering, and provenance. Do not import this adapter into live `_retrieve()`.

### Phase 3 — Paired retrieval evaluation

Run baseline and SUN simulation against frozen labeled evidence. Publish per-case results, aggregate metrics, corpus hash, code revision, environment, and failure audit.

### Phase 4 — Opt-in shadow observation in app.ask

Only after offline correctness is demonstrated, add a read-only shadow hook after guard and request resolution. It may log a minimized projection receipt, but must not change hits, graph flags, answer, or persistent state. Preserve failure isolation.

### Phase 5 — Controlled assisted retrieval

Consider only after held-out gains, zero policy violations, acceptable overhead, and review of all material errors. Keep the existing baseline path as fallback. This phase requires explicit approval and a separate change.

## 8. Acceptance gate for the first practical milestone

The first milestone is complete when:
1. Projection contract and unit tests are implemented.
2. The offline simulation uses only existing retrieval APIs and preserves all source/time filters.
3. A paired benchmark shows where SUN helps, does not help, or harms retrieval.
4. All false positives and misses are reviewed.
5. No production behavior has changed.

A decision to keep SUN shadow-only is an acceptable result if the evidence does not justify assisted retrieval.

## 9. Files and interfaces inspected

- `src/cpu_llm/pipeline.py`: `Appliance.ask`, `_ask_single`, `_retrieve`, `_resonate`, `_channel`, `_passages`, and existing SUN entry point.
- `src/cpu_llm/retrieval.py`: `VectorPrismIndex.encode_query`, `intent_for`, `search`, and `search_allowed`.
- `src/cpu_llm/prompt_intent.py`: `route_prompt`, `select_channel_answer`, and `rank_channel_hits`.
- `src/cpu_llm/channels.py`: six channel readers and evidence-reading contracts.
- `src/cpu_llm/access.py`: trusted caller and source-scope semantics.
- `src/cpu_llm/semantic_request_ir.py` and `semantic_request_compiler.py`: current pre-routing semantic IR and compiler.
- `docs/flag-routing-review.md`: existing graph order, holds, and routing contract.

This audit was performed against `research/sun-main-integration`. It is a repository-grounded design proposal, not a claim that retrieval integration has been implemented or benchmarked.

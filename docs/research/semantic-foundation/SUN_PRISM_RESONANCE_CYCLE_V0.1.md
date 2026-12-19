# SUN PrismResonance cycle v0.1

## Decision and observed gap

The original appliance combines VectorPrism, sentence-tag spreading activation
(`ResonanceTags.recall_candidates` via `_with_resonance_paragraphs`), typed graph
hydration, and amplitude-based PrismResonance ranking. The SUN scenario provider
previously used only dense retrieval and graph hydration; its dynamic hops also
bypassed resonance. The native diagnostic had sentence tags disabled.

In the frozen six historical misses, previous logs showed 10/22 annotated
evidence chunks initially, 13/22 after graph expansion, 14/22 after hopping.
Of 44 new hop rows, one matched an additional annotation. An isolated local
sentence-tag replay located the missing dev-216 evidence but did not improve
the other five. These are retrieval measurements, not answer accuracy.

## Cycle and responsibilities

1. Original pipeline and its protected answer decisions run unchanged.
2. Eligible SUN scenario uses existing scoped dense retrieval and reciprocal
   rank fusion. Activate existing PrismResonance recall on original question
   plus scenario, preserve dense rows, hydrate up to eight additional chunks.
3. Hydrate graph evidence and evaluate source-scoped root relationships,
   qualified conditions, logical goals and missing proof obligations.
4. For each existing bounded hop, retrieve the missing target using VectorPrism.
   Activate PrismResonance using original question, scenario AND target. Suppress
   already known rows; admit up to four additional resonance rows before graph
   hydration. Context remains attached even for a foundation law target.
5. Existing graph, relational dataset and conceptual reasoning nodes form
   candidate chains; newly identified missing obligations drive further hops.
   Source-grounded, independently replayed verification is the only proof
   admission mechanism. Missing or ambiguous goals remain unresolved.

Recall uses the original helper. No alternate index, retraining, direct DB
writes, new reasoning engine, or calls to the mutable original `_resonate`
ranking node (which ingests amplitudes). Future shadow amplitude ranking must
first have an independently tested read-only API. Tag activation is advisory;
shared word senses, hub suppression and score are not logical relations or
proof. Context attachment does not fully solve polysemy or domain admission;
future work must distinguish contextual senses before scheduling foundation
laws, and handle missing goals, scoped sections/lists and proof obligations.

## Controls and diagnostics

- Existing `resonance_tags=True` is enabled on the native research appliance
  for both paired modes; the original default remains off. If not provisioned,
  SUN reports `not_configured`, does not silently imply resonance ran, and
  retains dense/graph candidates. Historical requests skip current tags.
- Read-only retrieval, current scoped hydration, stable source IDs, SHA-256,
  no promotion, no new knowledge writes. Record the initial and per-hop
  recall status, query hash, recall duration, accepted IDs/hashes, scores,
  expanded indication and shared-word count. No raw search text in new
  resonance telemetry. Original helper does not distinguish an ambiguous
  sense from zero new candidates; both are `no_new_candidates`.
- Initial combined 40-row cap; hopping keeps 2 rounds, 4 searches, 4 dense
  hits per search, 12 new rows total and 40 combined. Four resonance additions
  per hop are within these limits; the existing recall loads its scoped tag
  component and cannot be preempted inside a call; deadline is cooperative.
- Regression tests cover read-only spreading activation, ACL, duplicate and
  stale-source risks, bounded recall, failure isolation and context-preserving
  hop invocation. Native CI requires initial and per-hop recall telemetry,
  retained original paired API contracts, existing proof controls, and
  offline annotation coverage (base, resonance, graph, hops). Compare output
  and wall time before any promotion. No labels are used for retrieval.

## Ingestion-to-retrieval continuity amendment (2026-12-20)

The original ingestion pathway already registers each chunk's normalized
1024-dimensional resonance amplitude against its document ID and article
group, registers word markers, and records the word-to-document co-activation
edges via `IngestTaxonomyIndexer` and `bind_word_taxonomy`. With
`resonance_tags=True`, it additionally stores every eligible sentence and its
word postings in the existing tag store. Preserve the original VectorPrism
tensor; adding a word marker does not overwrite its trained dense coordinates.
The in-memory relational stamp is not a persisted change to the vector.

SUN now also consumes the original vector/word co-activation lookup
(`recall_document_ids` / `most_related`) after sentence spreading activation,
both initially and in each guarded hop. Source slugs derive only from authorized
seed rows; exact IDs are filtered before current-vector hydration. The current
text must match a query content word. Up to two additional ledger candidates
per call are appended after sentence recall, within the existing combined
40-row and 12-hop-row ceilings. Distinguish sentence and vector-word discovery
in the receipt and report the ledger overlap and availability. No new vector
encoding, mutation of stored tensors, or calls to mutable resonance rankers.

Native CI now captures actual ingestion method calls, checks all current chunk
amplitudes match the stored dense cores, verifies the expected word-marker
co-activation edges and sentence tags, confirms retrieval calls the original
co-activation lookup, and forbids ingestion, linking and consolidation during
independent shadow retrieval. This is coverage/continuity testing, not proof
that every additional passage is relevant or a new answer is correct.

# Shared semantic query graph — experimental specification

## Problem and boundary

VectorPrism retrieval and PrismThinker proof admission were using different
representations. Ingestion persisted qualified candidates; the proof binder
accepted only an exact ground grammar. The previous native frozen ConditionalQA
24 replay had no verified decisions despite improved evidence recall. This
proposal is a bounded first repair, not a claim that general language is solved.
No new model or LLM, corpus-specific vocabulary, trained weights, or logical node.

## Numbered data flow

1. **Document ingest:** compile exact source clauses and candidate dependency
   frames with the existing configured spaCy parser (if available). Retain source
   span/hash, predicate, roles, polarity, modality, and qualification markers.
   Open dependency frames are explicitly unresolved candidates, not typed facts.
2. **VectorPrism:** encode each unique endpoint using the existing endpoint
   encoding/cache. Store all six tensor slices in the existing knowledge-graph
   document sidecar, with the source frames, foundation release and model version.
   PrismCortex remains a storage layer; no inference is assigned to it.
3. **Request:** build an ephemeral graph using the same frame schema and parser.
   Separate user assumptions, request goal, and source candidates by origin.
   Permit only explicitly reversible surface normalization (selected negative
   contractions, complete independent AND clauses, a positive polar entailment
   question introduction); preserve all original text. Unparsed alternatives,
   modal scope, uncertain referents and hidden conditions do not become facts.
4. **VectorPrism retrieval:** keep the original question and scenario; optionally
   add one normalized retrieval variant when normalization changed a ground-ready
   prompt. Reuse the complete prompt tensor for intent and retrieval. Existing
   scope, top-10 fusion and graph passage policy apply.
5. **Relation alignment:** load only source graphs for already-authorized current
   passages, matching source digest, foundation release and model version.
   Compare subject to subject and object to object with actual VectorPrism
   channel metrics. Independently expose channel enabled/available/calibrated
   state; do not sum incomparable scores or infer identity from similarity.
   Limit to 24 frames per chunk, 40 retrieved chunks, 12 query frames and 12
   advisory matches. Historical snapshots do not use current sidecar graphs.
6. **PrismThinker:** recompile the request and original quoted source rules
   independently. Ground premises must satisfy the exact reviewed grammar and
   source/scope checks. Explicitly source-stated bridges can chain concept states:
   e.g. link up -> link ready, terminal running -> terminal active. Vector
   matches and open dependency frames never enter the executable rule set.
   Existing deductive, nonmonotonic, causal and compositional nodes retain their
   established roles. Other conceptual nodes should consume validated structures
   only via their applicable node contracts, not all be invoked indiscriminately.
7. **Verification and response:** independent bounded closure and node trace
   replay verify all proofs; citations identify contributing source spans.
   Unsupported or conflicting cases are held. Prompt graph and assumptions are
   not written into the index or reusable knowledge.

## Experiment design

Feature flag CPU_LLM_SEMANTIC_QUERY_GRAPH=1 alongside the prior condition-binding
flag. Default off. Re-ingest for stored graph availability, no schema migration.
Existing 600-case ground matrix runs both with flag off and on. Additional
natural surface and unsafe-counterexample tests, exact-source/version/scope checks,
six-channel actual metric contract checks with synthetic tensors, and query
non-persistence test. Native controlled suite expands from 16 to 26 cases.
Frozen original and structured 24-question runs keep prior dataset IDs, documents,
sources and labels, measuring retrieval recall, graph coverage separately from
verified label accuracy and wrong verified decisions. Hotpot/discovery regressions
run with the feature enabled; these paths do not yet consume the scenario graph.

## Remaining gap

Candidate coverage is not semantic entailment. The graph provides a common
representation and explicit structural alignment; the open-language frames
remain advisory. The first implementation covers bounded positive polar goals
and ground statements, not arbitrary event semantics, generic quantifiers,
cross-sentence coreference, modal/temporal/deontic scope, implicit prerequisites,
or synonym substitution. Source-side dependency candidates cannot represent
all these meanings formally. For broader cases, collect stratified real examples
with independent gold roles, bindings, exceptions and proof obligations, build
a checked compositional semantic compiler, and evaluate false-admission rates
before expanding executable grammar. Source-backed bridges are required when
states/relations differ; no query-specific hard-coded aliases. General chat,
non-scenario routing and all 18 conceptual nodes are not upgraded by this pilot.
Storage uses the existing SQLite knowledge-graph sidecar rather than creating a
second reasoning store or changing PrismCortex. Dependency parser and actual
checkpoint integration require CI; pure local tests use no installed spaCy or
Torch. Additional ingestion storage/time should be measured before production.

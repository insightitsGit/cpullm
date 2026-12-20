# SUN relation-level trace v0.1

Purpose: locate the first rejected executable relation in each of the 24 benchmark
requests, without introducing a new reasoning algorithm or changing admission.

Enable only on the research path with CPU_LLM_SUN_RELATION_TRACE=1 and
CPU_LLM_SUN_DEEP_TRACE=1 (and SUN enabled). The separate existing
CPU_LLM_SUN_TRACE_WORDS switch enables readable observations for the public
benchmark; otherwise input and span values are hashed. Do not enable raw-word
logging for sensitive workloads. No external sink is introduced.

* Ingestion: the existing source compiler optionally collects one bounded
  diagnostic sidecar per chunk (32 exact clause spans, hashes, compiler result
  summary, nested reason codes and omitted count). The executable rule receipt
  is unchanged. No second parser invocation. Existing stored graphs without this
  sidecar report not_recorded; re-ingestion is needed for clause diagnostics.
* Retrieval: preserve existing per-word rank, taxonomy and PrismResonance
  events. Group A logs predicate attachments, roles, qualifiers, root candidates,
  references, dictionary sense summaries and search targets; B logs source
  frame roles and qualified-attachment audit. Source records match current
  authorized rows by hash and exact spans; duplicate reads are deduplicated.
* Language plan: report registered/applied/deferred reasoning nodes, unresolved
  leaves, phrase-mask coverage and relation search targets.
* Compiler: separate goal and fallback candidate diagnostic, each scenario clause,
  and source clause observations (even if A fails before source replay).
  Mark admission and distinguish actual node execution from non-invocation.
  Source clause sidecar is ingestion observation only, not independent replay.
* Hops: log selected tasks, scoped search, refreshed contracts, new source
  clauses and existing proof/dynamic-chain summaries.
* Boundary and Wisdom: separate post-gate events record candidate validation,
  verifier replay and Wisdom stop reason/outcome/research task types.

Native CI prints SUN_RELATION_TRACE per benchmark case. JSONL contains the full
bounded events and stage trace; raw controlled replay flags are off. Existing
request-local limits and omitted counters remain in force. No new proof, index
mutation during retrieval, promotion, search or nodes are introduced. Compare
original response equality and controlled replay tests before analyzing the
new logs. Native timing is observational; this is not a performance benchmark.

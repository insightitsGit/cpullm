# Hybrid AI Engine: predicate extraction design

## Goals and boundaries
CPU-first, optional LLM augmentation. Local extraction always executes; no provider can assert verified facts. Existing reasoning routes remain unchanged. This first increment is a candidate service, not a production ingestion replacement.

## Execution
Authorized rows -> local Python rules -> optional local parser adapter -> optional LLM adapter -> strict source-span validation -> canonical candidate output -> future semantic validator -> relational memory -> reasoning tools.

Modes: offline (no LLM invocation), hybrid (local plus optional LLM), llm_assisted (same local baseline, optional LLM on all authorized rows in v1). Hybrid and assisted currently share execution behavior; unresolved-only routing is deferred. Provider callbacks receive only scoped rows and a timeout budget. LLM invocation requires explicit allow_llm. No implicit network or model downloads. Local adapters are trusted configuration and must operate offline.

## Contract
Provider returns a list of candidate dictionaries with subject, relation, object, source document_id/start/end/text/sha256, polarity and qualifiers (optional). Engine validates exact source span and hash, rejects malformed batches atomically, stamps provider identity and unverified_candidate. Span validity is not semantic entailment. Candidate outputs never enter verified reasoning memory automatically. Provider exceptions and TimeoutError preserve local results with typed degradation. Transport adapter must enforce its own deadline; synchronous callback cannot be forcibly interrupted. Hard process isolation is deferred.

## Limits and security
Scope filter before provider invocation. Reject duplicate source IDs. Cap 1000 rows, 2 million characters, 5000 candidates per adapter. No exception text in results. No remote disclosure without explicit configuration. No production API changes.

## Tests and rollout
Offline no LLM call, missing provider, disabled provider, timeout, malformed or forged source, unauthorized source, local adapter failure, deterministic baseline. Next: concrete spaCy adapter with preinstalled model, VectorPrism mapping, real LLM transport with deadline, independent semantic validation, held-out benchmark. Compare coverage, precision, abstention, latency and final answer accuracy. Do not claim superiority before measurement.

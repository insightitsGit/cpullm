# MRS retry and typed intermediate candidate: shadow experiment

Approved next experiment after feasibility run 50635591501 (23/24 questions,
20/24 scenarios, 14/22 B fields; 13 raw unparsed sentences). Engine and native
pipeline stay unchanged. No new parser dependencies in the production package.

## Data flow

1. Re-run the frozen raw 24 and 22 annotated B passages at the original 512 MB
   budgets. Record raw baseline separately; no expected-answer labels in parsing.
2. Classify parser stderr as resource_limit, no_parse or true process/error.
   Only resource_limit retries at 1536 MB chart/unpack and 30 s timeout; compare
   exact-text coverage with baseline. No unconditional production budget increase.
3. For zero readings, generate at most three distance-one spelling alternatives
   with a pinned general dictionary, one unknown lowercase non-protected token
   per sentence. Preserve original spans and edits. No KB B term or gold label
   used to choose an A reading. No change to source text, no proof from corrected
   text; a successful variant remains unconfirmed. Valid-word grammatical errors,
   list boundaries and pronouns remain explicit gaps rather than guessed repairs.
4. Project all MRS readings into a typed candidate: predicates, variables,
   role edges, handle constraints (qeq is not equality), exact source/assumption
   origin and spans, HCONS/ICONS, roots, separate ambiguity and blockers.
   Reuse bundled FoundationStore, existing semantic root schema, query dictionary
   and KB observation function. A root or word observation is a hint, not a fact.
   Source passage provenance is archived offline; no production tenant access
   or promotion. Role attachment, polarity, modality, unknown arguments,
   quantification and coreference require independent adjudication.
5. Produce candidate route names from the existing 18-node registry. No user
   or parsed claims trigger execution. A separate controlled exact-grammar
   smoke test calls the existing deductive node with one authored source fact
   and a matching goal; absence of the fact must not prove the goal. The
   smoke test is **not** an MRS-to-proof integration or benchmark answer.
6. Review scope and role annotations before creating the actual execution
   adapter. Existing relational data, compiled source admission,
   PrismResonance, dynamic chains and Wisdom remain authoritative interfaces.
   Never select a reading merely because it matches a retrieved answer.
   Raw coverage, candidate-variant recovery, semantic accuracy and verified
   answer accuracy remain separate measures.

## Safety and performance

No runtime imports of the optional candidate module; no engine, retrieval,
index or ingestion changes. Versioned dependency in research workflow only.
Every typed candidate is explicitly non-executable and admission false.
All readings retained, no automatic sense selection. Logging includes retry
classification, alternative edits, original sentence offsets, typed predicates,
roles, candidate nodes, source hashes and blockers. The parser receipt is
separate from the research projection. Re-run existing regression/native CI;
do not infer production latency from standalone subprocess measurements.

Next gate: independently annotated A/B interpretation and measured wrong
scope/roles; only a verified exact executable mapping may be passed to
the existing deterministic verifier. Do not equate parse completion with
answer correctness. Unresolved data stays unknown.

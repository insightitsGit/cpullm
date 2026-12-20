# SUN end-to-end semantic execution contract v0.4

Status: integration design and staged implementation, 2026-12-20.
Controlling companion to SUN_INTELLIGENCE_LAYER_V0.2.md (v0.3 amendment).
This is an additive specialist, not a replacement CPU-LLM runtime, index,
planner, verifier, or answer generator.

## 1. Begin/end and consumers

Two entry points: existing authorized document ingestion and existing
authenticated ordinary `app.ask`. Ingestion ends when the original index,
resonance ledger and source graph version are published via the existing
lifecycle. Query execution ends when the original API returns its final
response plus, only if eligible, one validated shadow receipt. No new public
endpoint, second app.ask, autonomous process, external model, or global learned
state. The original PrismGuard -> VectorPrism -> PrismResonance -> existing
reasoning/verification/realization/audit path is authoritative. The existing
API finalization invokes `attach_semantic_understanding` after that path;
native paired tests instrument that actual call.

Today the receipt is consumed by diagnostics/evaluation, not by the public
answer renderer. Future consumers are (1) the existing scoped retrieval
planner consuming guarded missing-premise/keyword targets; (2) existing typed
reasoning nodes consuming validated role bindings and prior supported
conclusions; (3) the existing verifier receiving replayable source rules and
goals; (4) existing answer/audit/realization consuming only an independently
approved verified result through a separately approved integration gate.
Do not wire advisory output into any current production consumer implicitly.
No direct answer replacement, vector rewrite, source write, global knowledge
promotion or bypass of a protected clarification. A verified proof can still
be inapplicable to the user's question or current source snapshot.

## 2. Ingest and publish

Input: tenant, current authorized KB/document identity, original text, version,
chunk IDs/offsets and existing ingestion settings. Keep the original chunking
and tensor pipeline; preserve existing PrismResonance vector/word coactivation
and sentence-tag registration. Reuse KnowledgeGraph.prepare/replace to build
source dependency frames, root/qualified relations, compositional operators,
existing compiler candidates and optional KB lexicon observations. Persist in
existing foundation_documents graph payload; carry source hash, model and
foundation release. Current lexicon is bounded per chunk and retrieved-only,
not an independent KB-wide index. Replacement/deletion invalidates old support;
no prompt or answer corpus enters ingestion. Failure of any new optional
sidecar must not create fabricated evidence; isolate/preserve original ingest
where existing transaction semantics permit (verify with failure-injection).
No new ingestion transaction guarantees are claimed.

Future domain-wide term index: authorized KB/document/version/term keys,
rebuildable from existing graph sidecars; atomic lifecycle or explicit
not-ready status; exact source hydration, deletion/ACL invalidation,
per-tenant scope; deterministic limits. Observed words/usage are not aliases,
predicates or verified laws. Curated mappings require independent review,
version pin, negative controls and rollback; collisions across KB namespaces
do not identify concepts. Store reviewed shared foundations separately from
tenant observations.

## 3. Request packet and contract

Request packet: request_id, tenant/caller scope, original prompt SHA-256,
verbatim question and unverified scenario, flags, model/foundation/lexicon
versions, source snapshot, deadline and budgets. Reuse caller context; never
accept caller-supplied scope from language. Current SUN excludes as_of,
stateful, compound, strict and specialist paths. A standalone WH question,
multi-intent or protected clarification is not yet a SUN entry point; later
eligibility must be reviewed separately. Report rejection via gated telemetry,
not by bypassing it. On initialization/configuration mismatch return original.

| Data | Schema/ownership | Authority |
| --- | --- | --- |
| A | prompt_graph + semantic_language_plan, exact separate question/scenario spans | goals, candidate senses, unverified user assumptions |
| B | current scoped retrieved rows + semantic_for_documents + qualified/rule sidecars | source assertions, not universal facts; source rules replayed |
| Alignment | request-local role/direction/predicate/qualifier/identity constraints and source refs | advisory unless explicit reviewed mapping independently accepted |
| Executable goal | existing five-field atom, full coverage, polarity, modality, conditions; no silent flattening | query target, not a fact |
| C | node receipts with ordered premises, original IDs/hashes, condition/authority class, decision/proof status | hypothesis/diagnostic unless existing verifier establishes proof |
| Return | semantic-understanding-node-v1 attached after original finalization | shadow, promotion blocked, index_write false |

Use existing atom format and existing typed node contracts. Future complex goal
tree operators include AND, OR, NOT, IF, modal, quantifier and reference;
unsupported nodes remain explicit blockers, never string-trimmed into facts.
Keep distinct interrogative goal, scenario assumption and hypothetical
antecedent namespaces. A reference binding must be unique and independently
replayed from original language and scoped evidence. B similarities cannot
choose intent or authorize a binding. Relations, keyword values and dictionary
senses are role-local: preserve actor/object, direction, polarity, scope,
units, tense, modality, particle and counterevidence.

## 4. Query execution state machine

1. Original pipeline performs guard, planner, retrieval, reasoning, audit and
   final response. Existing protections are unchanged. `attach_semantic_understanding`
   checks eligibility, raw/sanitized guard, tenant, flags, compatible foundation
   and existing `parse_scenario`; never invoke from within itself.
2. `execute_scenario` produces A using existing parser, dictionary and grammar;
   base question/full scenario reciprocal rank retrieval with existing index.
   Consult original PrismResonance before `_with_graph_paragraphs`; hydrate
   section/list candidates within row bounds. Read B graphs with exact hash
   and scope; align root/role/dictionary usage. Preserve original candidate set.
3. Existing `ReasoningContext.bind_conditions` is first proof attempt.
   On supported unresolved status use `logical_binding.bind_compiled`:
   independently compile original question/scenario and each selected source,
   validate exact receipt equality, source completeness and exceptions, call
   existing deductive/nonmonotonic nodes and independent closure verifier.
   A/B advisory plan should supply typed binding candidates/obligations, never
   replace full original-span replay. Existing compiler today does not consume
   that plan; staged increments must close this gap.
4. If language cannot compile, distinguish **unsupported syntax** (needs a
   compiler capability), **ambiguous reference/sense** (may use more contextual
   evidence or clarification), **missing source role/value/premise** (retrieval),
   **source compile failure** (ingested assertion grammar), **conflict** and
   **budget/availability**. Do not retry unchanged text endlessly.
5. For unresolved but semantically interpretable A, propose missing-role/value
   and premise targets; relation-first retrieval, raw/keyword fallback inside
   semantic candidates, then guarded PrismResonance/VectorPrism and exact graph
   hydration using the common hop budgets. Re-read B and rebuild request-local
   alignment for each changed source union. Current hops skip compile replay for
   absent goal; future source-dependent bindings must re-run the original compiler
   and independent resolution when B changes. Simple source-independent syntax
   failures should not be recompiled every hop. No additional unbudgeted search.
6. Dynamic C execution reuses `compound.executor`, `semantic_chain`,
   `reasoning.registry`, `ReasoningContext` and current verifier. Candidate
   structure may nominate another search or a typed node; validated inference
   may become a new typed premise only under a reviewed composition contract.
   Preserve provenance DAG, disallow cycles/reverse joins/cross-KB identity,
   and stop on verified closure, conflict, unchanged inputs or exhausted budget.
7. At boundary `_candidate_receipt` validates scope, version/sha, span, outcome
   shape and proof provenance. Existing verifier establishes supported scoped
   conclusions; hop proof remains separately labeled trace, not top-level
   candidate_decision. Future consumer adapter must explicitly reconcile
   direct/hop outcomes and rerun final proof/current source checks; no automatic
   promotion. Original result fields never change. Provider error -> original
   + bounded error kind; unsupported/protected/denied -> original unmodified.

## 5. Existing 18 nodes: applicability, not fanout

All are registered in reasoning/registry.py; current runtime invokes a subset.
Typed inputs (consult concrete implementation before activating any new adapter):
deductive (facts/rules/goal); nonmonotonic (prerequisite, conclusion, explicit
defeaters/facts); compositional (parts with defined operator); causal (explicit
directed edges/cause/effect); analogical (role-ordered endpoint embeddings);
modal (accessible world truth values); temporal (intervals or complete truth
trace); spatial (actual regions); counterfactual (validated intervention model);
inductive (representative observations); abductive (supported competing
hypotheses and explanatory coverage); argumentation (claims/attack graph);
fuzzy (defined memberships); probabilistic (calibrated model); rough_set (universe
and equivalence); evidential (justified mass assignment); case_based (comparable
cases/outcomes); possibilistic (grounded possibility distribution).
Missing typed input => defer, not invent score/model/truth. Node receipts from
modal/causal/analogy/composition coverage are not entailments unless separately
supported by verifier. Physical law candidates from base foundation remain
retrieval hints until independently approved with conditions/units/domain.

## 6. Concrete first implementation: explicit conditional question

P0 dev-4 class: single trailing IF clause (one independently complete polar
interrogative + one independently compilable declarative antecedent, no nested
scope/coordination, no unsupported roles/references). Example:
"Is the applicant eligible if the applicant is registered?" The unchanged
compiler must compile both exact surfaces independently; preserve question
offsets and IF marker. Original scenario clauses still require full coverage.
No changing "will" to "must", no copying roles, no injecting source-derived
identity, no silently stripping unresolved antecedent. IF antecedent is
request-local hypothetical, never asserted or stored. Use existing
`evaluate_bound_groups` to validate conditional implication with temporary
antecedent; return existing verified_conditional shape with sufficient condition
and exact source-backed proof; if no verified outcome, unresolved. Do not
invent an additional hypothetical condition from source for this increment.
Even an assumption-only goal must remain unproved. Require explicit opt-in
CPU_LLM_STRUCTURED_QUERY=1 in addition to SUN node and logical compiler;
default off. Compiler and verifier receipt must retain conditional context.
Tests: positive and explicit-negative consequence, false/unsupported antecedent,
blocked scenario, ambiguous references, nested/or/and clauses, flag off,
contradictory inputs and no source proof. Native control independent of corpus.
This is one proof-capable grammar subset, not a complete generic interpreter.

## 7. Remaining design/implementation gates

| Gap / current evidence | Next increment and gate |
| --- | --- |
| 0/24 independent raw goals compiled despite 18/22 evidence on six misses in prior run | explicit IF first; reference/possessive, compound/exception/list, modal and role binding with independently adjudicated IR; test each original question and unseen variants |
| Source compiler can reject all clauses even when gold chunks retrieved | symmetric source compiler/structured rule IR; immutable full replay and conflict/defeater completeness; report distinct A/B failures |
| Stored lexical observations only read from retrieved rows | scoped KB-wide lookup, lifecycle/ACL tests, disambiguation, reviewed mappings, latency bounds |
| A/B alignment advisory; missing roles cannot drive verified identity | explicit typed binding proposals with original-span and source witness, independent replay, no score admission; candidate-specific missing-premise queues |
| Hop proof skips absent goal | distinguish syntax vs context; context-sensitive rebind per new union with verifier, no repeated identical parser or new unbounded loop |
| C dynamic chain advisory, only subset nodes called | typed dispatch per registry, lineage, verified node-specific composition adapters, no speculative premises |
| Normal route protected/compound for benchmark | keep gate; separately trace planner and clarify eligibility under explicit approval; no direct raw diagnostic promoted |
| Ingest/query version and resource budget | pin snapshots, measure original disabled parity, enabled p50/p95/CPU/memory/storage, fail-closed on drift, shared cooperative deadline covering more than hops |
| Diagnostics and evaluation | first failed stage, raw span coverage, exact relation/keyword/resonance contributions, node call receipts, conditional proof closure; opt-in text trace, scoped retention; gold annotation outside runtime only |

Run paired 24-case original contract preservation, independent raw-goal and
proof accuracy separately (not historical reviewed-label accuracy), trusted
positive/negative controls, unseen domain and polysemy tests, deterministic
repeat, ACL/version/stale/tamper/deletion tests. Current hop bounds: two rounds,
four scoped searches, four vector candidates per call, twelve extra/forty
combined rows and cooperative ten seconds between backend calls. This is not
a whole-request hard timeout. All new capabilities remain shadow and default
off until independent tests and separate promotion approval. The complete
design target is not a claim that every transition is implemented.

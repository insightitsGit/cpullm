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

## 8. Standalone specialist and relation-first lexical fallback (v0.5 amendment)

There are two supported invocation modes with the same execution and receipt
validator, not two separate engines:

- Automatic: original app.ask -> existing post-finalization eligibility gate ->
  shared SUN execution -> validated receipt attached, original answer unchanged.
- Explicit: app.semantic_understanding(message, caller=trusted_context) ->
  CallerContext tenant/source validation, strict-evidence refusal, feature
  flag, guard, supported request grammar and configuration -> shared SUN
  execution -> standalone read-only receipt (execution_mode=standalone,
  baseline_status=standalone, promotion=blocked). No app.ask or synthetic answer,
  no process-wide flag changes, no storage writes. This is a trusted in-process
  method, not an unauthenticated network endpoint. A caller is mandatory. Accept
  existing explicit scenario format and a single polar question without context;
  WH/multi-intent and broader grammar remain unsupported. Public API and
  automatic eligibility are unchanged.

Example, with the existing configured appliance and an authenticated scope
provided by the host:

```python
receipt = app.semantic_understanding(
    "Is the applicant eligible if the applicant is registered?",
    caller=trusted_context,
)
# candidate_decision and candidate_evidence only if the existing verifier
# independently replayed a direct proof. Hop proof remains separately labeled.
```

**KB-wide lexical lookup.** CPU_LLM_KB_LEXICON_INDEX=1 creates derived
foundation_kb_lexicon postings inside the existing tenant graph database
during ingestion (requires existing KB lexicon/semantic graph flags for
observations). Exact token and action-lemma keys; no synonym admission.
Foreign-key cascade follows foundation_documents deletion/replacement, including
with the flag switched off. Current release/model and source hashes are
carried; read-only SQL lookup filters exact source ACL before ranking, limits
to 16 distinct non-stop query terms and four candidates, and interrupts after
a bounded SQLite instruction budget. Existing KBs require re-ingestion to
populate the new postings; no background migration or prompt learning.
Source IDs are only leads. Current vector-index chunks must be hydrated,
source-scope filtered and hash checked before use. The lexical call is one of
the existing four guarded hop searches, after proof/language/relation targets,
and still uses the existing PrismResonance and graph hydration. It can be
starved by higher-priority proof tasks and does not change primary retrieval.

**Contextual A/B relation fallback.** CPU_LLM_RELATION_GROUNDING=1 compares
same predicate/particle, representation and compatible known polarity/modality
before comparing exact role values or role-local keyword intersections.
Reverse subject/object matches, different predicate, stale/foreign source
graphs and duplicate chunk versions are excluded. The candidate receipt
contains A span, source quote/hash, exact/missing roles and matched keywords.
A partial match may nominate a query using only the actual A values; B mismatched
roles never establish identity or rewrite an atom. An exact whole-role candidate
suppresses keyword fallback. Initial language plan and every changed hop union
rebuild candidates; receipts are scope/hash/span checked at the existing boundary.
Existing proof obligations retain priority. The current compiler still cannot
admit contextual identity bindings automatically: unresolved syntax remains
unresolved; an alignment is not sufficient to replay a proof. Next: independently
replayable exact reference binding and richer source-side grammar.

Both additions default off. Native tests exercise the standalone method,
empty-scope refusal, persisted scoped lexical lookup and original response
preservation. Targeted unit tests exercise standalone denial/no app.ask,
postings deletion/ACL/version, relation-role filtering and exact lexical hop
hydration. Larger-scale latency/storage and independent accuracy testing remain
necessary before enabling or promoting. No claim of solving all 24 goals.

## PrismWisdom / Group D (v0.6 design amendment)

See [PRISM_WISDOM_DESIGN_V0.1.md](PRISM_WISDOM_DESIGN_V0.1.md) for conditional intelligence, uncertainty-driven exploration, vocabulary AND relation grounding rooted in authorized Group B evidence, A/C/D authority, shared execution budgets, existing node and realizer reuse, and remaining gaps. This is a design-only extension; neither production nor standalone Wisdom execution is implemented yet. SUN remains the language/logic compiler and the original engine remains authoritative.

## v0.7 implementation correction and executable role binding

The preceding v0.6 wording describes the original design checkpoint.
PrismWisdom now has a controlled shadow/standalone implementation (commit
c83c7a8, successful CI 50610550803), not production promotion. The next
controlled A/B executable handoff is documented in
[SUN_CONTEXTUAL_EXECUTABLE_BINDING_V0.1.md](SUN_CONTEXTUAL_EXECUTABLE_BINDING_V0.1.md).
It does not replace the independently verified compiler, proof nodes,
foundation, or original engine; general language compilation remains open.

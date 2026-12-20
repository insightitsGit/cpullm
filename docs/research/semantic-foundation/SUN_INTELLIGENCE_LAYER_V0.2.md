# SUN intelligence layer: foundation-guided chunk hopping v0.2

Decision: one additive intelligence layer on top of existing VectorPrism, PrismCortex,
semantic graph, condition binding, PrismThinker/conceptual reasoning and verification.
No replacement index, reasoning engine, ordinary dispatcher, or answer path.

## Shared semantic foundation

The same immutable foundation supplies lexical root relationships, directional
causal/mechanism edges and physical-law candidates to retrieval and reasoning.
Search admission is deliberately broader than proof admission. Foundation
draft laws (all six current mechanics rules) remain non-executable search
targets with explicit conditions. The schema must distinguish source-stated
facts, hypotheses, causal possibilities, and independently reviewed executable
laws. Do not silently convert "impact can change deformation" into the universal
claim that every impact permanently changes shape. Future approved law packs
need source provenance, conditions, units, validity domain, reviewed version
hash, validated initial conditions and existing node/checker contracts.

## Additive execution sequence

1. Original pipeline, guard, tenant/source scope, existing retrieval, existing
   reasoning and response finalization run unchanged.
2. Eligible unresolved single-scenario SUN provider interprets query and
   source graph in shadow mode; existing provider binding runs first.
3. If enabled separately (CPU_LLM_SEMANTIC_HOPS=1, default off), generate
   search targets from missing proof premises, directed foundation edges
   (up to two layers), draft law concept sets and root relation roles.
   Guard every query. Never use benchmark labels or arbitrary external tools.
4. Use existing scoped VectorPrism search, original PrismResonance sentence-tag recall,
   and _with_graph_paragraphs, reusing
   its typed graph neighborhood and exact chunk hydration. Do not rerun
   app.ask, use an additional index, overwrite initial candidate rows or add
   cross-tenant sources. Deduplicate and retain exact hashes.
5. For a compiled goal, replay existing logical binding on the union of
   retrieved chunks using the current source graph. The existing deductive
   checker and source-scope completeness gate determine the candidate.
   Missing premises exposed by the checker can plan a second search round.
   If a goal is not compiled, report retrieval candidates only.
6. For explicit unambiguous causal questions, reuse the existing ReasoningContext
   / foundation_reasoning conceptual causal node on exact source-stated edges.
   Its connectivity reading is advisory, never causal proof or probability.
   Other existing nodes require their own valid typed inputs; no blind fanout.
7. Record search target, reason, round, new source IDs and hashes, proof replay
   status, and optionally the conceptual node receipt; no automatic promotion
   or index writes. Existing completed/clarification/conflict/strict/history
   routes retain ownership.

Limits: two retrieval rounds, four scoped search calls, four vector candidates
per call, at most twelve extra unique chunks and forty combined chunks; ten
second cooperative deadline between calls (cannot preempt a single backend
call). Preserve initial response and candidate status even if hopping fails.

## Validation and release gates

- Synthetic tests: root and draft-law target semantics, missing-premise-driven
  second hop, independent verifier evidence validation, cross-source ACL,
  bounded calls, existing proofs protected.
- Native controls from independent authored two-chunk rule chain and directed
  source-causal chain; report actual retrieved chunks, existing verifier replay
  and conceptual node status. Frozen 24 paired preservation and independent
  coverage separately; do not score connectivity/extra hits as answers.
- No assertion that current automatic accuracy or historical reviewed-policy
  accuracy improves. Existing 24 cases generally fail complete goal admission;
  hopping does not itself solve references, scope, or modality.
- Next: independently annotated goal/premise structures, compare retrieval
  benefit against equal-budget dense-only control, approved source-backed law
  packs mapped to existing checked mathematical/causal methods, section/list
  scope and independently reviewed promotion. General non-scenario requests
  still use existing engine; expand eligibility only after separate review.

## Relational conceptual expansion (RCE)

The dynamic-node extension is specified in [SUN RCE v0.2](SUN_DYNAMIC_NODE_CHAIN_V0.2.md).
It adds bounded deeper paths, diverse alternative mechanisms and cross-KB
role-aligned analogical review using the existing Synthesis, Compound executor,
reasoning registry and Foundation, preserving the original four-search shadow budget.

## PrismResonance integration amendment (2026-12-19)

[SUN PrismResonance cycle v0.1](SUN_PRISM_RESONANCE_CYCLE_V0.1.md) supersedes
the retrieval-only step above. Recall runs before initial graph hydration and
every guarded dynamic hop; it is not a replacement for VectorPrism or proof
verification. The default original engine, historical paths and protected gates
are unchanged.

Ingestion and retrieval continuity now includes the original vector-word
co-activation ledger as well as sentence-level resonance; see the amendment
in SUN_PRISM_RESONANCE_CYCLE_V0.1.md.

## Consolidated architecture and adaptive KB lexicon (v0.3 amendment, 2026-12-20)

This amendment is the controlling integration design, not a new engine. It
consolidates the earlier root, language, RCE, PrismResonance, diagnostics and
dictionary specifications. It supersedes any suggestion that retrieval similarity
or a conceptual node's advisory output alone grants proof admission.

### Two coordinated pipelines

**Ingestion** (authorized tenant/source, existing chunk IDs and lifecycle):

1. Keep the existing chunker, VectorPrism encoding, PrismResonance ingestion
   word/vector co-activation ledger and sentence tags intact.
2. Extract source-stated relations, qualified edges, dependency/raw role spans,
   compositional scope/modality, lexical senses and roots using the existing
   foundation, parser and semantic graph. Retain original text and hashes.
3. Attach versioned domain vocabulary observations to each existing source graph.
   They accumulate with new KBs, and are removed/replaced with their originating
   chunks. Each observation is contextual usage, never an executable predicate
   or universal fact. No separate embedding/index or global tenant-shared learning.
4. Persist through the existing graph lifecycle alongside the original ingestion.
   A future scoped lexical index may accelerate domain-wide lookups, but must be
   derived transactionally from the same authorized source records.

**Query and logic** (original engine first; SUN shadow only for eligible requests):

1. Group A = prompt's parsed semantic graph: original words/spans, entities,
   references, verb/particle senses, roles, negation, modality, conditions,
   raw values, requested goals and user assumptions. Dictionary/grammar helps
   enumerate meanings, never asserts them. Unknown senses remain unknown.
2. Group B = current authorized source graph: exact source assertions, rules,
   qualifications, raw role values and domain terminology; distinct from
   foundation search hints, reviewed laws and user assumptions.
3. Form semantic relation candidates from A first; search B via existing
   VectorPrism/PrismResonance and graph hydration. Compare direction, actor,
   object, scope, lexical sense and qualifiers before any raw-value binding.
   Match exact keywords and role-local phrases within semantically plausible
   candidates when retrieval is insufficient. Relation-first keyword grounding
   is a separately bounded fallback, not a new primary retriever or proof.
   Its ranking must be calibrated independently; it is not delivered by the
   vocabulary observation patch.
4. Compile typed goals and assumptions from A and supported mappings in B.
   Preserve quantifiers, nested conditions, modal operators, reference
   ambiguity, units, exceptions and source scope; bind a variable only with
   explicit identity/type/value evidence. Both A and B use the same reviewed
   lexicon but source observations cannot rewrite an atom.
5. Existing 18 conceptual reasoning nodes and the existing logical verifier form
   a dynamic typed DAG, not unconditional fanout. Dispatch applicable nodes using
   their existing contracts; a node may expose a missing premise or propose a
   new relation. Distinguish candidate composition, analogy, causal connectivity,
   hypothesis and validated inference. Group C holds derived candidates, ordered
   premises, lineage, node receipt, scope and proof status. Only a checker-approved
   C conclusion can be considered a proof premise under an explicitly reviewed
   composition contract; advisory C may nominate the next search only.
6. In each bounded hop, guard the target, consult VectorPrism and PrismResonance,
   hydrate exact current authorized chunks, revalidate B, update A/B bindings and
   replay the existing verifier. Explore vertical chains, horizontal alternative
   paths and role-aligned cross-domain analogies without transferring identity or
   law across domains. Stop on proof closure, conflict, budget, or unresolved
   obligations; preserve the original answer regardless.
7. Emit stage/word/action/role/node receipts and failure categories with source
   IDs/hashes and budget usage. Trace text is opt-in and tenant scoped; no prompt
   learning, automatic promotion, or user-facing answer replacement.

### Growing the domain vocabulary safely

Three tiers with different authority:

| Tier | Contents | Authority |
| --- | --- | --- |
| Reviewed static lexicon | Existing query dictionary, phrasal senses, grammar, foundation terms, exact reviewed mappings | Only explicitly supported mappings may compile |
| KB observations | Exact token occurrences, parser action lemmas/particles and role spans in current chunks | Advisory evidence of usage only |
| Proposed domain dictionary | Future clustered senses, aliases, terminology, slang, units and role signatures corroborated across sources | Candidate until independently reviewed, versioned and tested; never automatic proof |

Example: a metallurgy KB says "The technician anneals the alloy." Ingestion
records the new word and observed action/roles; the user asks "Who anneals the
alloy?" Group A and B can report the same contextual action and term. This is
not an assertion that annealing always changes hardness, nor a license to
equate it with every heat treatment. Multiple documents may show new patterns;
future proposed sense entries must retain domain, source, direction, modality,
conditions, conflicting usages and independent support counts. “Charge” in
finance, physics and law must not collapse to one sense. Source deletion must
withdraw derived support; revoked scope must immediately hide the observation.
Promotion requires reviewed mapping/negative controls and a pinned lexicon
version with rollback. Repeated frequency alone never proves meaning or truth.

### First implementation increment

Opt-in CPU_LLM_KB_LEXICON=1 (also requires existing foundation and
CPU_LLM_SEMANTIC_QUERY_GRAPH=1 for persistence). `kb_lexicon.py` adds a
`kb-lexicon-observations-v1` sidecar in the existing source graph generated by
`KnowledgeGraph.prepare` and persisted/replaced through the existing
`foundation_documents` payload. At most 128 distinct ASCII lexical tokens and
24 dependency actions per chunk, eight role spans per action. No new parser
call; without parser frames, token observations alone are stored. No backfill
of old KBs until re-ingestion. The language plan matches exact case-folded
tokens or lemma+particle against current scoped retrieved graphs (up to 40
rows, 24 matched sources); hash and exact sidecar reconstruction are required.
No rank changes, query expansion, semantic alias admission, source write on
query, or new proofs. This is observational infrastructure, not yet a full
adaptive dictionary. Default off preserves the ordinary path.

### Gap review and ordered implementation gates

- **P0 natural language to executable structure:** resolve anaphora, role
  identity, event coreference, implicit subjects, compound questions and nested
  conditions/modal scope; independently annotate goals/premises and compare
  parser structure to exact source spans. Do not equate retrieval coverage with
  goal compilation. Last validated reference: run 50594037930 retained 24/24
  original response contracts but compiled 0/24 independent raw goals; final
  evidence coverage for the six historical misses was 18/22.
- **P0 evidence closure:** measure proof-required chunk recall and residual missing
  premises by question, first blocker, and same-budget dense vs resonance vs
  relation/keyword fallback. Add independently annotated and adversarial distractor
  sets. Preserve current budgets and source-scope verification.
- **P1 domain lexicon:** current observation is retrieved-chunk only, bounded
  ASCII tokens plus existing dependency frames, no independent KB-wide lookup;
  add source-scoped inverted lookup in existing storage, multiword terms,
  morphology, disambiguation, corroboration/de-duplication, versioned reviewed
  mappings, incremental backfill and lifecycle/ACL tests. Capture false matches
  and unknown/ambiguous senses. Never learn from prompt text or answer labels.
- **P1 dynamic execution:** current RCE invokes selected applicable nodes, not all
  18; inventory existing typed input/output requirements, register validated
  adapters only, define explicit C-to-node transitions and proof lineage.
  Distinguish hypothetical paths from checked conclusions and stop cycles.
- **P1 world knowledge:** foundation causal and physical-law candidates are not
  automatically executable; add approved source-backed laws with boundary
  conditions, unit checks and existing verifiers before admission.
- **P1 performance and reliability:** benchmark default-off parity, enabled
  ingest overhead/storage growth, authorized lookup precision/coverage and p50/p95
  latency on large/multi-KB corpora; test replacement/deletion, tenant isolation,
  stale/tampered sidecars, malformed parser data and deterministic repeats.
  Native 24-case paired CI plus independent raw-goal/proof accuracy and exact
  controls remain release gates. No promotion until independently reviewed.

Related specifications: SUN_ROOT_PROFILE_V0.1.md,
SUN_LANGUAGE_COMPILER_GAP_V0.1.md, SUN_COMPOSITIONAL_COMPILER_DESIGN_V0.1.md,
SUN_DICTIONARY_RELATIONAL_BINDING_V0.1.md, SUN_RELATION_FIRST_KEYWORD_GROUNDING_V0.1.md,
SUN_DYNAMIC_NODE_CHAIN_V0.2.md, SUN_PRISM_RESONANCE_CYCLE_V0.1.md,
SUN_STAGE_DIAGNOSTICS_V0.1.md and SUN_DEEP_CALL_TRACE_V0.1.md.

## End-to-end execution contract (v0.4)

See [SUN_END_TO_END_EXECUTION_V0.4.md](SUN_END_TO_END_EXECUTION_V0.4.md) for the controlling entry/exit, data contracts, current consumers, gap review and staged implementation gates.

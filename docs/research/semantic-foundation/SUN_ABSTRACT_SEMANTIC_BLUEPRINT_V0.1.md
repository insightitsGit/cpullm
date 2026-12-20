# SUN abstract semantic blueprint and relational data layer — v0.1

Status: initial implementation in shadow research, 2026-12-20. No new
verified benchmark answers are claimed. Branch: research/semantic-understanding-node. Depends on the
existing shared semantic contract, dictionary binding, root profile, dynamic
node chain, PrismResonance cycle, Wisdom and source-structure specifications.

## 1. Motivation and recorded next work

Run #37 at 5d03e18ae9df231d2d56af693c4674028334c181 passed the
regression (208 tests) and native compiler (13 tests) jobs; all 24 paired
original response contracts were unchanged. Gold evidence retrieval improved
from 89/110 to 90/110, while only 1/24 independent goals, 0/65 observed
scenario-clause attempts and 1/1097 source clause observations compiled.
No independent real-case answer was verified. The historical six misses are
dev-4, dev-28, dev-119, dev-33, dev-216 and dev-86. Three have all expected
evidence in retrieval. The bottleneck is semantic interpretation and its
handoff to executable logic, not only retrieval.

Retain the following five recommendations as implementation work packages:
1. Reconstruct cross-chunk structures with exact, independently replayable
   multi-span evidence; adjacency alone must not assert membership.
2. Strengthen semantic role binding using existing relational datasets,
   foundation concepts, PrismLexicon and the ingestion-grown KB lexicon.
3. Support coordinated predicates and multi-sentence logical structures
   without dropping conditions, negation, or scope.
4. Resolve request-local pronouns through validated identity relations;
   explicitly represent ambiguity.
5. Feed typed, admitted structures to the existing 18 reasoning nodes,
   with dynamic chaining, evidence replay and PrismWisdom.

The user proposes learning and storing abstract semantic patterns and their
concrete bindings during ingestion, then using the same abstraction to
understand Group A, retrieve Group B, and execute the logical relationship.
This design is the shared substrate for all five work packages.

## 2. Architectural decision: two views of the same evidence

A blueprint is a typed, role-labelled relation or expression, independent of
the surface grammar or the particular entities occupying its roles.
A binding is a scoped mapping from a slot in that blueprint to a specific
entity, class, value, event, or unresolved mention with exact evidence.

Example (illustrative notation, not existing predicate IDs):
- "My mother lives in Germany." -> lives_in(resident:person, location:country)
  with resident bound to the request-local maternal referent, and location
  bound to Germany, where the type has been validated.
- "A person lives in the UK." -> same abstract pattern, with a different
  resident and country; respects existential quantification.
- "My friend lives in Germany." -> same pattern, distinct person.
- "You live in the UK." -> same candidate shape, but 'you' requires speaker /
  addressee context; a policy's generic 'you' is not the user by default.

Matching the abstract pattern does not equate the variables' bindings.
Person type does not establish kinship, citizenship, residence, eligibility,
truth of another statement, or equality between people. Country type does
not equate UK and Germany. Preserve all underlying raw values, aliases,
type hierarchy, roles, provenance, direction, number, tense, polarity,
quantifier, modality, time, scope, exceptions and uncertainty.

The system needs both layers: generalized relation shape for broad discovery;
specific grounded bindings for precise evidence and proof. Never flatten a
concrete fact into an unrestricted general rule. A pattern observed 100 times
is not automatically a universal law; frequencies are discovery statistics,
not truth probabilities. A type signature is a constraint, not an assertion.
The source's own explicitly quantified rule or reviewed foundation policy
plus source-supported conditions must authorize actual generalization/use.

## 3. Reuse actual existing components (no second engine)

The repository already includes:
- foundation_store.py + data/semantic_foundation.json: 33 existing concept
  IDs including person, place, physical_object, event, and predicate IDs
  including is_a, lives_in, located_in, impacts, causes, obligation.
  The foundation snapshot is read-only; draft rules are not premises.
- semantic_root_profile.py + data/semantic_root_schema.json: existing
  predicate-root and role candidate projection and A/B alignment.
- semantic_query_graph.py, knowledge_graph.py, qualified_relations.py:
  exact dependency frames, modal qualifiers, graph storage and provenance.
- query_dictionary.py, prismlexicon.py, kb_lexicon.py / kb_lexicon_index.py:
  existing lexical normalization, alternatives and scoped ingested postings.
- semantic_contract.py, semantic_language_plan.py, compositional_semantics.py,
  contextual_logic_binding.py, logical_compiler.py, logical_binding.py:
  shared contract, request roles, operator stacks, existing proof compiler.
- sun_source_structure.py, semantic_section_scope.py, semantic_hops.py,
  semantic_resonance.py, semantic_chain.py: sibling hydration, root matching,
  existing bounded discovery/resonance and dynamic chaining.
- reasoning/registry.py and prism_wisdom.py: all 18 existing reasoning
  nodes and independent proof/conditional outcome verification.

Build the proposed semantic blueprint as an additive derived projection
and index inside the existing knowledge graph. Share the foundation's type
and predicate IDs where available; introduce only reviewed versioned
missing class/role definitions, e.g. country as a subtype of place,
kinship roles, shipment origin/destination and recipient. These are proposed
definitions, not evidence that a particular mention is of that type.
Do not mutate the immutable foundation globally on private KB ingest.
Use a reviewed reusable type vocabulary and a separate scope-local derived
binding/pattern catalog. Extend the KB lexicon with observed aliases and
role contexts; do not auto-promote newly observed synonyms or slang.

## 4. Data contract and storage

Proposed version: sun-semantic-blueprint-v1. Exact fields to be finalized by
the implementation; first migration is additive and default disabled.
A canonical serialization with stable sorted keys, exact spans and explicit
ordered operator trees yields deterministic SHA-256 IDs. Never hash surface
text alone for identity or use normalized spelling as proof of equality.

A. Blueprint definition (abstract shape):
- blueprint_id, schema, foundation_release, lexicon_release, compiler_version
- relation_kind (state, event, condition, class assertion, rule, expression)
- predicate_id or candidate lemma, ordered named slots with allowed type
  sets / cardinality and explicit equality/distinctness constraints;
  role order is canonical but never swaps source with destination
- expression tree: AND, OR, NOT, IF, UNLESS, quantified variable domains,
  modality/aspect/operator nesting, time and scope constraints. Unrecognized
  operators remain unresolved. If any constituent is unresolved, retain it;
  do not silently elide it.
- kind/status: observed_shape, candidate_shape, or reviewed_rule_schema;
  observed shape has reasoning_admission=false and promotion=blocked.
  A rule schema is not an executable rule until instantiated and replayed.

B. Source occurrence and binding (one record per exact source expression):
- owner scope and exact document/chunk IDs, version, ordering, source hash,
  start/end offsets for every supporting span. For multi-span expressions
  keep all anchors and explicit structure/continuation receipts.
- blueprint_id, occurrence_id, source_text_hash, frame reference,
  concrete bindings: {slot_id, surface_span, entity_ref/value_ref, candidate
  types, type witness IDs, lexical sense evidence, resolution_status}.
- explicit assertion/rule/quotation/assumption origin, authority, polarity,
  modal stack, time scope, ambiguity alternatives, unresolved spans.
- lexical or type evidence references and replay receipt of any rule.
  A B observation is only a candidate source assertion until independently
  checked; no inference admission from index lookup, type or similarity.
- Every identity is source- or request-scoped unless independently verified
  canonical entity identity is available. No common-name merging. Raw names
  and private occurrence data do not go into global public type vocabulary.
  Never persist Group A prompt/scenario bindings to the B catalog.

C. Derived postings (lookup only; scoped):
- blueprint_id -> occurrence IDs, document IDs, hashes, release and ACL
- predicate + role/type signature, exact bound terms, entity keys, time
  and modality/scope as applicable -> occurrences.
- provenance for alias/type lookup and source-scope-specific counts.
  For ambiguous/untyped mentions retain alternatives for retrieval only.
  No posting is a sourced answer or executable rule.

Suggested physical storage: add a derived blueprint occurrence and posting
table to the existing knowledge_graph SQLite database alongside
foundation_documents and foundation_kb_lexicon; use the existing
foundation document lifecycle and exact hash/source access checks. Keep
bounded definitions in a versioned foundational pack only if reviewed;
private derived definitions/occurrences must be scoped too. On replace,
correction, source deletion and re-ingestion atomically replace/retract all
dependent postings; invalidating a supporting chunk invalidates a multi-span
record. Rebuild from original text, never from output or stale inferred facts.
Preserve existing vector/PrismResonance IDs and marks; no second vector index
or reinterpretation of historical data as current data. Historical queries
must respect the existing as-of policy or abstain from using the new sidecar.

## 5. End-to-end flow

Ingestion (B):
1. Existing extraction, chunking and PrismResonance ingestion continue unchanged.
2. Existing lexical and dependency observations identify role spans and
   relation candidates; type/alias candidates come from foundation/KB context.
3. Build entity/mention binding receipts and typed relation/logic shape.
   Where reliable, save the original statement or explicit rule expression.
   Preserve unknown values and competing interpretations; no fabricated facts.
4. Construct candidate multi-span blueprints only when complete structure
   can be reconstructed with verified spans, order and scope. Before a
   multi-span replay gate exists, store lineage and search hints only.
5. Publish scoped, versioned blueprint occurrences and keys in the existing
   graph transaction. Existing legacy ingestion stays authoritative.

Request (A):
1. PrismGuard / existing entry; parse prompt and scenario using the same
   shared abstraction, lexical and root vocabulary versions. Separate matrix
   goal from embedded actions and scenario assumptions.
2. "My mother" gives a candidate person-type referent connected by a maternal
   relation to the speaker; "her" can bind only to a unique supported
   discourse referent, never from spelling/gender or a B retrieval guess.
   Record alternatives and leave ambiguous references unbound.
3. Perform existing raw and relation-aware retrieval with PrismResonance.
   For insufficient or ambiguous coverage, lookup matching abstract shapes
   in scoped postings, then retrieve actual associated chunks through the
   existing access/version guards. Abstract match alone cannot fetch all
   people/countries or substitute actual bound values for new facts.
4. Rank deterministic candidate hits by canonical predicate/role match,
   compatible type, exact entity/value/keyword agreement, scope, then
   existing retrieval score and stable document ID tie-break. Exact
   contradiction/mismatch is not a positive match. Preserve contrary
   sources for conflict review. Limit generic fanout; exact bound keywords
   refine abstract matches in large documents.
5. For missing role/type/condition evidence follow a bounded hop across
   related blueprints, adjacent chunks or foundation edge hints using
   existing semantic_hops / PrismResonance. Rebuild the A/B contract on
   newly hydrated rows. All hops retain original role and binding
   constraints; same type or graph connectivity alone is not evidence.
6. Independently validate the source occurrence, all participating spans,
   hashes, typed bindings, role attachment and scope with the existing
   compiler/replay verifier. Bridge accepted expressions to existing
   logical atoms or explicitly typed node inputs; unsupported expression
   shapes stay structured candidates. No weakening of completeness or
   proof gates. Group A assumptions remain conditional, not B facts.
7. C (reasoning results): existing registered nodes evaluate only their
   validated required data. The compositional node assembles structure;
   deductive applies explicit rules with type guards; modal preserves
   desire/permission/necessity/capability; temporal/spatial check grounded
   intervals or regions; causal/counterfactual need validated directed
   relation/intervention models; nonmonotonic handles explicit exceptions;
   argumentation/evidential handle grounded competing claims/evidence;
   analogical, inductive, abductive, case_based, fuzzy, probabilistic,
   possibilistic, rough_set use only their existing required support and
   return advisory outputs unless independently verified. Do not force a
   call to all 18 nodes, count node votes as proof, or fabricate probabilities.
8. Dynamic chain uses C to derive new search tasks/obligations, not B writes.
   PrismWisdom independently replays provenance, rule, assumptions, node
   result and authorized source words before rendering a verified or
   conditional answer. For missing facts, provide supported possibilities
   and identify missing factors; never invent evidence or claim certainty.
   The legacy engine's response and promotion gate remain untouched.

## 6. Examples and safety distinctions

Shipment / VAT (dev-216-style, illustrative):
    desire(send(sender:person, recipient:person, item:parcel,
                origin:country, destination:country))
Bindings may be sender=request speaker, recipient=named friend Annita
candidate, item=gift parcel, origin=UK. Source phrase "from UK" is an origin
candidate; friend residence in South Africa is separately lives_in
(person,country). It is not proof of the parcel destination. "Would like to"
is desire, not an actual shipment or future necessity. A verified destination
requires an explicit send-to binding or independently supported premise;
spelling normalization of "percel" is a lexical candidate. The policy
blueprint might be obligation(pay(payer:person, tax:tax, item:parcel))
conditional on explicitly sourced jurisdiction, destination, value,
classification and exemptions. Match action/object/conditions and exact
bindings; cannot conclude VAT liability from general international shipping
or a person's residence. No assumed actual purchase/pay/send.

VAT refund style:
    permission(request_refund(claimant:person, tax:tax, item:vehicle))
    reduced_rate(tax:tax, item:vehicle)
These are related but different predicates; a reduced-rate rule is not a
refund rule. A typed claimant is not necessarily legally eligible.
"Claim back" should remain sense alternatives until role-safe normalization.

Physics:
    impact(agent:physical_object, patient:physical_object)
    may(change_state(patient:physical_object, property:shape))
A source-backed possible effect can inform a query about a glass hitting a
floor. The abstraction supports the transfer of an applicable conditional
rule, not universal claims that objects always deform or glass always breaks.
Preserve direction and conditions such as supplied drop height, material
properties and surface. Unspecified quantities remain unknown; cite source
conditions and ask for missing values. Do not infer causal direction merely
from a nearby state-change phrase.

Domain extension: "Jordan" could be a place or person; distinct bindings
and exact source context are necessary. British/German citizenship is not
equivalent to country residence. "All applicants must submit a form" is an
explicit scoped rule; "one applicant submitted a form" is an occurrence, not
a general obligation. Negated facts and OR alternatives must never become
positive independent facts.

## 7. Implementation and verification plan

P0 — baseline / contract: freeze Run #37 receipts, record the five work
packages, design fixtures; formalize canonical typed expression and exact
span/binding validator. Add a default-off flag CPU_LLM_SUN_BLUEPRINT=1 and
require existing logical compiler/semantic research controls for execution.
Define allowlisted, versioned types and predicates; flag off keeps original
absence of sidecar work (short-circuit before construction).

P1 — ingestion projection + bounded derived postings, initially diagnostic:
extend existing graph ingestion, lexicon and root profile; test deterministic
SHA-256 IDs, correct roles and original spans, correction/delete/ACL barriers,
no privacy leakage, two different bindings under one pattern; re-ingest
research corpus only. Measure ingestion overhead, storage and lookup latency.

P2 — Group A projection + structural retrieval in shadow: reuse same
constructor; test paraphrase matching with distinct identities, generic
vs concrete variables, lexical ambiguity, qualified predicates, exact
keywords, reversed direction, conflicting facts, nested operators. Preserve
baseline results and log abstract match, exact binding match/mismatch,
candidate rejections, hop receipts and evidence coverage. Start with at most
4 new blueprint candidates per existing hop within existing overall budgets;
no unlimited scan, no duplicate parser/embedding calls, stable tie-breaks,
unchanged access and deadline checks. If lookup fails, old retrieval remains.

P3 — compositional/multi-span and identity replay: implement work packages
1, 3, 4 on this layer; multi-span complete evidence, same scope/version,
exact source spans, explicit grouping, no cross-document implicit relations.
Require all components, block when rule, referent, type, modality, time or
scope is unverified. Use exact whole-expression independent replay.
Add negative controls for conflicting identities, multiple possible referents,
unbounded existential/universal conversion and partial source lists.

P4 — node integration (work package 5): existing compiler and logical_binding
consume typed receipts; route supported structures to existing nodes,
independently verify final proof and conditionals; dynamically request missing
evidence without writing B. PrismWisdom renders only supported conclusions.
Controlled gold-free synthetic tests first; no benchmark-specific rules.

P5 — run paired native 24-question benchmark + legacy controls with new
flag explicitly off, including all six historical misses and out-of-domain
fixtures. Keep all word/role/node logs, hashed unless research raw-word
mode is explicitly enabled; log spans and reasons, not private entity IDs
across scopes. Report candidate-vs-replayed goal/assumption/source counts,
binding matches, unresolved type and identity counts, source structures
reconstructed, pre/post evidence recall, false matches, verified decisions,
admission failures, unsupported-output rate, original response parity,
latency p50/p95, ingest overhead, memory and index growth. Distinguish
historical 18/24 aggregate from current paired exact metrics; no claims of
improvement based on CI pass alone.

Release gates: original response contracts unchanged; no ungrounded proof,
cross-tenant disclosure, mutable foundation or inferred B writes; native
shadow accuracy and performance measured on fixed hardware/corpus and
baseline. Set explicit tolerated latency/ingest/storage thresholds before
any rollout; no automatic promotion. The new index and standalone SUN
blueprint inspect/compile path must work with CPU-only, deterministic,
bounded operations, and no requirement for a new LLM or a replacement engine.
Rollback is disabling the flag and ignoring derived postings. The user approved implementation after the design review. Exact performance
thresholds remain to be agreed before any rollout.


## 8. Initial implementation checkpoint (2026-12-20)

Implemented P0–P2 working slice in the repository:
- Default-off CPU_LLM_SUN_BLUEPRINT, reviewed versioned seed taxonomy,
  deterministic typed signatures, original exact role spans, scoped mention
  IDs (not global entities), modal/qualifier/scope observations and exact
  same-text class assertion candidates. Existing foundational senses and
  predicate candidates are reused. New KB text automatically contributes
  observed shapes and local binding witnesses, not global ontology changes.
- Persist source blueprints and exact compiled-rule digest/span references
  during existing graph ingestion. Derived scoped SQLite postings support
  bounded role/type + exact literal lookups; document lifecycle cascades
  invalidate postings, and the existing hop loader checks current hashes.
  No new global store, vector rewrite or prompt persistence.
- Reproject A/B from current validated frames for independent contract
  checking; record exact binding agreement/disagreement, not identity
  merging. One blueprint lookup is queued after proof obligations and
  contract targets, reusing the existing four-search/twelve-row budgets,
  PrismResonance, graph hydration, compiler and dynamic chain.
- Initial P3/P4 executable slice: lossless geographic residence
  (live/reside/dwell in an explicit supported country literal) through
  the existing lexical/compiler/typed contextual guard and independent
  proof replay. Controlled case: my mother is an applicant and resides in
  Germany; every applicant who lives in Germany is eligible. Proof is
  conditional on A and B, with wrong country, polarity, absent type or
  mismatched person controls. No generic proof admission from shape matches.
- Deep traces, contract metrics, benchmark coverage summary, native parser
  and graph-transaction tests; original controlled replay disables flag.

Limitations: this is the first implementation slice, not a general
semantic compiler. Type vocabulary is a small reviewed candidate seed,
not an exhaustive country/person/entity catalog. Current lookup requires
at least one exact literal surface match and a wholly typed signature.
Multi-span executable proof, generalized operator trees/quantifiers and
coordination, broader lexical/type discovery, ambiguous pronoun binding,
and arbitrary typed-role execution through all applicable reasoning nodes
remain P3/P4 follow-up. No new unconditional answer or native performance
claim before the full CI run. Current contract replay uses the bundled
foundation release; custom releases abstain from blueprint contract
validation until an explicit release resolver is provided.

## 9. Composition checkpoint and CI #39 incident

Run #39 passed regression and 22 native compiler controls. Its 24-question
benchmark and both legacy replays stopped at appliance initialization:
Hugging Face returned HTTP 429 for the unchanged all-mpnet-base-v2 model.
No real-case evidence coverage, reasoning accuracy or performance result
can be calculated from that run. CI now warms the same CPU model once with
bounded retry, restores/saves its cache, and uses it offline for the probes
after successful preflight. No model replacement or mock benchmark.

New default-off CPU_LLM_SUN_BLUEPRINT_COMPOSITION flag (requires blueprint,
structural and logical compiler flags) adds:
- Explicit counted cross-chunk all-lists. Example: “Every applicant must do
  all of the following two things:” in the anchor paragraph, followed by
  two marked items in separate contiguous original paragraph IDs. Count,
  same marker, exact full spans, no intervening/gapped chunks, terminal
  period on last item and matching current source hashes are required.
  Store one group receipt on each member during ingestion. Admission
  requires every member retrieved and its independently replayed single
  chunk receipt and group receipt to match; then replay the full group
  via the existing all-list compiler and type guard. A group with missing,
  changed, private or ambiguous fragments remains blocked. Evidence
  includes every original ordered span; no synthetic quote is presented
  as source text. PrismWisdom independently reconstructs and replays.
  A known extra marked item contradicts the explicit count. No inferred
  list membership from mere adjacency or arbitrary cross-document proof.
- Count-guided sibling hydration uses existing four-row maximum and
  current-source / ACL checks; pre-existing retrieval budgets remain.
- Explicit shared-subject positive coordination, e.g. “The applicant is
  registered and is eligible.” Compile each explicit predicate under the
  same exact subject, preserve full original sentence for all leaves,
  refuse partial success, OR, implicit predicate, negative/modal or scoped
  coordination. Existing independently explicit conjunction path unchanged.

Tests include full multi-span deductive/Wisdom replay, altered span, missing
members, stale hashes, ACL exclusion, count/marker disagreement, flag-off,
bounded hydration, shared-subject conjunction and native dependency parser
controls. These are intentionally narrow initial P3 controls; arbitrary
unmarked policy fragments, conditional coordination, explicit coreference
and open-domain multi-span proof remain unresolved. No new real-case
accuracy claim until the native benchmark runs successfully.

## 10. Request-local discourse and exact recipient roles (P3)

CI #40 completed both jobs using the unchanged native CPU embedding model.
Native compiler controls: 27 passed; original controlled condition replay:
26/26 expected outcomes (11 verified); original controlled logical replay:
16/16 expected outcomes (7 verified). The paired real-case probe returned
24/24 unchanged, 0/24 exact in both paths, 0 node admissions, 23 unresolved
independent goals, 0 independent proof replays. All 24 hops expanded the
evidence set (232 new sources total), none verified. The 15 protected or
complete-status cases and 9 existing-receipt/compound cases were not
admitted to the shadow node. These are benchmark diagnostics, not a
reproduction of the historical 18/24 baseline or a performance improvement.
Reconcile the historical benchmark configuration and admission/status
extraction before making an accuracy comparison. Do not weaken safety gates
to obtain a better score.

New default-off CPU_LLM_SUN_BLUEPRINT_REFERENCES (requires blueprint and
logical compiler; request resolution additionally requires semantic node
and contextual logic binding):
- A projection may observe person-type possessive mentions and exact
  third-person pronoun roles, keeping bounded candidate antecedent mention
  IDs from earlier A spans. They are not identity facts, rankings or B
  assertions. The contract independently recomputes the candidate projection.
- A controlled compiler independently validates one explicit typed
  antecedent in the first scenario clause. Example: "My mother is an
  applicant. She is registered." + "Is she eligible?" binds both occurrences
  of she to a request-local identifier. The lexical kinship reference is
  not a gender assertion. A named friend requires a prior explicit
  declaration, e.g. "She refers to my friend Annita." The declaration is
  request metadata, never a knowledge-base premise. Explicit declarations
  override the conventional kinship pronoun. No guessing from a name,
  B matches, nearest person, or embedding similarity.
- All scenario clauses must independently compile; mixed subjects,
  conflicting assumptions, incomplete/ambiguous references and unsupported
  clauses fail closed. The exact source class guard (e.g. "Every applicant
  who is registered is eligible.") still controls deduction. Group A is a
  set of assumptions, not evidence; group B is authorized replayed evidence.
  Existing verifier and PrismWisdom reconstruct from original A/B.
- Initial recipient-role slice retains parser-confirmed dative recipient
  for send/give/lend/show/offer in fully covered compositional modal actions.
  Example "I intend to send her the parcel." retains actor, action, object,
  local recipient and intention as distinct fields. No actual shipment,
  destination or legal entitlement is inferred from intention or recipient.
  Source dative parsing is flag-gated; source pronouns cannot become
  request identities. Source receipts require same-flag independent replay
  and reingestion for changed grammar. No global identity merge.
- Deep trace includes exact antecedent and pronoun span offsets, role,
  binding basis and declaration count, no new raw words in ordinary trace.
  Contract handoff reports local binding count, no candidate promotion.
  Original engine and legacy replays keep the flag off.

Tests cover exact local subject proof, Wisdom replay, named declaration,
unclear name, incompatible referent, competing subjects, contradictory
assumptions, unknown clause, flag off, source pronoun abstention, and
recipient-role preservation. Native parser verification is part of CI;
local environments without the native parser skip that control. Arbitrary
pronouns, plural references, multiple antecedents with disambiguating
relations, object reference in arbitrary event shapes, cross-sentence
source coreference and open-domain rule compilation remain out of scope.

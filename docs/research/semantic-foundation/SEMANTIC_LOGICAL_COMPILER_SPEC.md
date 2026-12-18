# Semantic-to-logical compiler (experimental, v1)

## Motivation
The shared query graph experiment captured 199 query frames, 1,386
retrieved source frames, and 90 role alignments over the original 24
ConditionalQA questions, but zero questions entered the reviewed ground
grammar. Seven had complete annotated evidence. Similarity and dependency
frames cannot, on their own, establish entailment. This iteration adds a
bounded structural compiler, not a new language model or a benchmark-specific
answer table.

## Numbered data flow

1. **Document ingestion:** the existing VectorPrism/knowledge-graph flow
   creates the same semantic frames and endpoint tensors. The existing
   configured parser also compiles eligible complete source clauses into
   logical records. Store the exact quote, span, chunk digest, schema,
   logical formula, variable binder, explicit scope and modalities in the
   current semantic graph sidecar. Retain the count of blocked clauses.
   PrismCortex remains storage; no reasoning responsibility moves to it.
2. **User interaction:** create the ephemeral query graph as before.
   Compile the goal and each scenario clause individually. First person is
   an explicit request-local individual or group, never a global alias;
   unsupported third-person references, unknown modal readings and
   incomplete roles are reported rather than silently resolved. Opaque
   candidate modal goals are not executable goals.
3. **VectorPrism retrieval:** existing six-channel retrieval and authorized
   semantic sidecar selection are unchanged. Alignment is a discovery cue;
   it cannot assert identity, change direction, erase qualifiers, or join
   unauthorized sources. No query graph or user assumption is persisted.
4. **Structural compilation:** use exact lexical lemmas and dependency
   roles for complete simple present/past events, explicit past passive
   with a named agent, and intransitive events. Preserve tense, negation,
   all lexical tokens and arguments; reject incomplete/ambiguous adjuncts,
   modality, generic/existential endpoints, implicit agents, coordination
   and other unsupported scope. Distinguish proper names from definite
   descriptions. Reviewed state/type relations remain compatible with
   the existing ground grammar. Explicit permitted/allowed-to statements
   have a distinct permission modality; capability, obligation, and
   possible-world readings do not become permission.
5. **Explicit quantification and grounding:** recognize single-variable
   rules with an explicit if-a/that-type binder or every/any-type-who
   permission clause. Ground only over bounded explicit request
   individuals or existing named subjects; class membership is an
   additional premise, not assumed by matching a type surface. No
   implicit universal second-person policy, arbitrary quantification,
   pronoun guesses, or cross-source identity join.
6. **PrismThinker and verification:** keep existing verified/conflicting
   legacy decisions. For uncovered language, load the stored source
   compiler receipts of authorized retrieved chunks only. Independently
   recompile their exact current text to reject tampering, omission and
   stale versions. Feed verified ground rules into the same bounded
   node and independent closure/replay engine. Deductive and applicable
   compositional/nonmonotonic/causal nodes retain their contracts; do not
   invoke every conceptual node or invent probabilities. Any incomplete
   retrieved source scope or blocked user clause prevents a promoted
   new-compiler decision; keep candidate obligations visible.
7. **Conditional answers:** if an explicit IF rule has an unknown,
   noncontradicted premise and its consequence has an independently
   replayed proof under that premise, emit a verified *sufficient
   implication*, not an actual yes/no determination. Hypothetical
   conditions remain separate from user assumptions. Do not claim that
   the condition is necessary or exhaustive. Source citation and proof
   are mandatory. Contradictions or negative evidence prevent unsafe
   hypothetical promotion.

## Evaluation
Feature flag CPU_LLM_LOGICAL_COMPILER=1, alongside semantic-query-graph and
condition-binding flags. Default off. Re-ingest for source compiler
receipts; no new DB schema; historical snapshots without corresponding
sidecar receipts do not use this proof route. Existing 600-case controlled
matrix and 26-case native binding replay remain unchanged. Unit tests
cover conditional implication, bound variable, identity, negation,
qualifier, scope, missing/stale/tampered/omitted receipts and no query
writes. Real configured parser tests cover open predicates, agent/patient,
active/passive equivalence, tense, and explicit permission vs ambiguous
modal. Additional native corpus (16 independent mechanism cases) compares
actual engine outcomes with predeclared labels. The frozen original 24
IDs, source text, evidence and labels remain unchanged. Report compiler
goal statuses, admitted assumptions, blocked clauses, source rule
candidates, verified decisions and errors separately from retrieval
recall. Hotpot/discovery jobs are regressions, not claims that their
non-scenario routing consumes the new compiler.

## Limitations
This is a proof-safe pilot, not a complete general-language compiler.
The configured dependency parser is fallible; full-coverage role gates
and independent rule replay mitigate but do not establish linguistic
correctness. Explicit universal syntax is deliberately limited.
Most natural policy documents contain unresolved modal, temporal,
coreference and section-level qualifications, so a valid compiler
candidate is not yet a complete answer. The current completeness gate
is conservative, will withhold many real questions, and should only be
relaxed with separately validated scope/defeater semantics. More work
is needed for general noun/event identification, multiple variables,
disjunction, explicit source-backed lexical equivalence, time intervals,
numeric constraints, policy applicability, and all 18 nodes' distinct
typed input contracts. Test each of these with held-out examples before
expanding admission. No LLM, corpus-specific shortcuts or new embedding
model are introduced. Local environment lacks spaCy/Torch, so actual
dependency-model and checkpoint integration are CI tests.

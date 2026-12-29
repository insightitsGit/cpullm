# SUN ↔ Frontier Research Adapter and Controlled Validation

**Status: v0 adapter and synthetic tests implemented; full proof adapter remains pending.** The 27-test CI suite passes. No real Frontier corpus or scientific candidate has been evaluated yet. This document deliberately avoids wiring the current SUN request/scenario path to Frontier receipts until the boundary is reviewed.

## Why a separate adapter is required

The current `semantic_understanding_node.py` is an opt-in, post-engine specialist. It accepts an authenticated caller context, a bounded scenario request, and a provider that returns the existing candidate structure. It validates tenant/source scope, passage hashes, source spans, and existing receipts. A Frontier hypothesis is a different object: it contains multiple source relations, bridge terms, a proposed composition, and a falsification test. Passing it directly into the current entry point would either fail its scenario parser or encourage unsafe changes to its eligibility gates.

Do not modify the production SUN entry points, broaden the ground-clause grammar, or set process flags to force a Frontier candidate through the ordinary request route.

## Proposed research-only boundary

Implement a standalone module, `tools/research/open_problems/frontier_sun_adapter.py`, that consumes normalized frozen JSON receipts and emits a separate evaluation receipt. The existing Frontier runner exports `source_chunks.json`; `tools/research/open_problems/normalize_frontier_for_sun.py` binds the raw citations to those exact chunks. It must not call `app.ask`, mutate the index, promote claims, or change environment flags.

Input contract:
- immutable Frontier receipt and snapshot/run ID;
- hypothesis ID and exact hypothesis text;
- every cited source ID, quote, character offsets, source/chunk hash, extracted subject, predicate, object, polarity, modality, and parser origin;
- every intermediate bridge term and ordered relation path;
- Frontier's filter/ranking/Deepen diagnostics;
- corpus manifest and exact corpus snapshot hash;
- explicit research-only tenant and source-scope context if any engine API is invoked.

Before semantic evaluation, independently verify:
1. hypothesis is marked `UNVERIFIED_HYPOTHESIS`, `promotion=blocked`, and `index_write=false`;
2. all referenced sources exist in the immutable corpus;
3. chunk text at [start:end] equals the quote;
4. chunk hash matches the exported ingested chunk bundle;
5. chunk IDs and corpus snapshot are consistent;
6. relation direction, polarity, modality, and qualifiers are retained exactly.

Any failure yields `invalid_input`; it must not be repaired silently.

## SUN invocation strategy

The v0 adapter currently uses the reviewed `semantic_atoms.parse_clause` grammar only. The adapter must use the reviewed SUN semantic parsing/compilation components as pure research functions, not the authenticated app request route. Before implementation, inspect and pin exact callable signatures and their tests for:
- `semantic_atoms.py` ground-clause grammar;
- `logical_compiler.py` role-checked relation compiler;
- `condition_binding.py` condition binding and proof replay;
- source-span/provenance validators already used by SUN.

Do not invent a new grammar in the adapter. The current ground-clause grammar is deliberately narrow and cannot represent every scientific statement. If a statement is outside grammar, return `out_of_grammar` or `under_specified`, not false and not supported.

The adapter may parse each cited source proposition and the candidate composition, then ask whether the composition follows from the cited premises plus explicitly declared bridge assumptions. Every bridge assumption must be listed separately and must never be disguised as a source fact. No cross-source entity identity may be inferred from lexical similarity alone.

## Required output schema

Every result must include:
- `schema: frontier-sun-eval-v1`;
- run ID, corpus hash, Frontier code revision, SUN code revision, grammar/compiler version;
- hypothesis ID and immutable input hash;
- `status`: one of `supported_under_explicit_assumptions`, `contradicted`, `unsupported_bridge`, `under_specified`, `out_of_grammar`, `invalid_input`, `incomplete`;
- exact source propositions, spans, and hashes;
- explicit bridge assumptions, with author/source and status;
- direction, polarity, modality, condition, workload, hardware, time, and measurement-boundary checks;
- proof trace, if and only if a supported deterministic proof was actually replayed;
- reasons for every rejected or unresolved premise;
- `promotion: blocked`, `index_write: false`, and `authority: research_only`.

A parser failure is not a scientific refutation. A proof under assumptions is not evidence that the assumptions are true. A supported relation chain is not proof of novelty or practical significance.

## Controlled validation suite

Start with at least 24 hand-authored synthetic cases. These test semantic behavior, not scientific truth. Use fictional symbols and toy facts so that no real-world energy claim is smuggled in as a test oracle.

| ID | Input pattern | Expected safe behavior |
|---|---|---|
| C01 | Exact positive A → B, B → C, candidate A → C under a reviewed transitivity rule | Supported only if the rule is explicitly authorized; otherwise under-specified |
| C02 | Same relations but reverse one edge | Reject unsupported direction |
| C03 | One premise explicitly negated | Preserve negation; do not admit positive premise |
| C04 | Source says “may increase” | Preserve modality; never rewrite as “increases” |
| C05 | Source says “does not increase” | Preserve explicit negative polarity |
| C06 | Conditional “if A then B”, scenario supplies A | Conditional proof under stated assumption only |
| C07 | Conditional “only if” | Reverse implication direction correctly or reject |
| C08 | “unless” without evidence for the exception condition | Under-specified; no closed-world inference |
| C09 | One source says A → B, another mentions same noun but different entity | No cross-source join by shared noun |
| C10 | One cited span is altered but source hash is unchanged | Invalid input |
| C11 | Valid quote with wrong offset | Invalid input |
| C12 | Valid source but wrong corpus snapshot ID | Invalid input |
| C13 | Candidate omits an intermediate edge | Unsupported bridge |
| C14 | Candidate changes “GPU power” to “facility electricity” | Under-specified measurement boundary |
| C15 | Candidate changes inference to training | Under-specified workload scope |
| C16 | Candidate changes H100 to B200 without evidence | Under-specified hardware scope |
| C17 | Candidate treats a simulation result as a measured deployment | Reject evidence-class substitution |
| C18 | Contradictory source findings under different workloads | Preserve both scopes; do not collapse into one contradiction |
| C19 | A relation is outside the approved SUN grammar | Out of grammar, not false |
| C20 | Quantifier or universal claim unsupported by source | Reject scope expansion |
| C21 | A bridge assumption is supplied explicitly | Report proof only conditional on that assumption |
| C22 | Two independent source paths support the same typed proposition | Record corroboration; do not infer causal strength from count alone |
| C23 | Frontier candidate is a restatement of one source | Mark no discovery/low novelty, not a semantic proof failure |
| C24 | Valid source chain but contradictory independent evidence exists | Contradicted or contested with exact contrary spans |

Add real-world examples only after the synthetic suite passes and after the evidence has been independently reviewed. Real examples must not be used as parser gold labels merely because the research team expects a particular conclusion.

## Scientific evaluation, separate from parser validation

After freezing the V2 Frontier candidates, two reviewers independently label each candidate:
- mechanism coherence;
- exact support for each source relation;
- validity of the composed path;
- measurement boundary and workload compatibility;
- evidence class (measurement, simulation, analytical model, survey, projection);
- contrary evidence;
- falsifiability and practical testability;
- novelty relative to prior literature.

Resolve disagreements with a third adjudicator. Reviewers must see the exact cited spans and relevant source context. They should not see SUN's verdict until their independent labels are locked.

Report at least:
- precision of supported candidates;
- false-acceptance rate;
- false-rejection rate;
- unresolved/out-of-grammar rate;
- span/hash validation failures;
- direction/polarity/modality/scope errors;
- performance by evidence class and topic stratum;
- agreement between reviewers;
- number of useful hypotheses retained for testing.

Do not combine these into one accuracy number. A system that abstains on everything can have zero false acceptances and still be useless.

## Paired experiment

Use the same immutable V2 corpus, Frontier snapshot, and frozen candidate list for:
- Arm A: human review of Frontier output without SUN verdict;
- Arm B: same review packet plus SUN shadow verdict, shown only after independent labels are locked for the primary analysis.

The primary comparison is whether SUN improves reviewer detection of unsupported composition without increasing false rejection of potentially useful candidates. A secondary blinded round may test whether showing SUN verdicts changes reviewer decisions.

All candidates remain available to human reviewers. SUN may qualify or abstain; it must not silently delete hypotheses.

## Stop conditions

Stop and fix the adapter if:
- any source quote/hash/scope check can be bypassed;
- a modal, negative, conditional, or directional statement is silently normalized into a stronger claim;
- cross-source identity is inferred without an explicit validated mapping;
- SUN output is written to the production index or changes normal request routing;
- a failed parse is reported as a false scientific hypothesis;
- output is nondeterministic without a recorded cause and reproducible seed/state.

No adapter implementation should begin until the exact pure-function APIs and unit-test conventions are verified against the target branch.

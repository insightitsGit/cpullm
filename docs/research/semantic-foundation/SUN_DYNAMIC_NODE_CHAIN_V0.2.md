# SUN relational conceptual expansion (RCE) v0.2 — shadow research

Supersedes the execution limits and selection policy in [v0.1](SUN_DYNAMIC_NODE_CHAIN_V0.1.md).
Complements [SUN intelligence layer](SUN_INTELLIGENCE_LAYER_V0.2.md) and root profile.

## Objective and invariants

Extend CPU-LLM's vision across chunks through three coordinated axes, not a second
reasoning engine or a denser bag of retrieved text. Root lexical senses, predicate
families, directed foundation relationships, conditions and law candidates remain
the common retrieval vocabulary. Source relations, hypotheses, node diagnostics,
and verified proofs remain different epistemic classes. The original engine and
its response, verifier, storage, authorization, strict/compound routes are unchanged.
Baseline completion, contradictions and verified proofs stop shadow expansion.

## Shared execution and evidence

Reuse `compound/executor.py::execute`, typed task envelopes and receipts, a private
registry and shared per-request deadline. `sun.compose` builds the existing Synthesis
`RelationIndex` from authorized, exact source spans extracted by the existing
knowledge graph and qualified-relation extractor. Reject competing source versions,
reverse joins, circular paths, qualified or negative statements as unconditional
edges, and any span/hash mismatch. `sun.review` runs actual `ReasoningContext.advise`
for the goal and selected candidates; each candidate gets its own span-restricted
relation packet, so another hypothesis cannot satisfy its connectivity diagnostic.
Only applicable nodes execute (causal connectivity, fuzzy coverage and existing
conditional checks where enabled). `sun.analogy` invokes the existing analogical
node for aligned observed pairs, not for ungrounded claims. No invented priors,
probabilities or truth degrees; abductive and other methods need their own validated
inputs. The independently replayed logical compiler remains the exclusive proof
candidate path; composed hypotheses/analogies never enter its premise set.

## Vertical axis

Reuse Discovery Synthesis `recombine` over up to four source-stated edges, three
composition generations, forward from the goal subject or backward from its object
without reversing predicates. Exact case/whitespace-normalized joins (no head-noun
or vector equivalence), acyclic ordered paths, and no inferred identity across KB
namespaces. A leading determiner may be normalized solely for goal focus. Preserve
all original predicate types and citations. Homogeneous causal paths retain
`causes` only as a hypothesis; mixed paths are `affects` candidates, not physical
laws. Candidate causal-node connectivity can nominate an unresolved next link in
either direction, even when no further evidence was retrieved in the prior round.
Do not suppress the missing-link query on the basis of an unrelated path.

## Horizontal axis

Reuse `alternatives` and `competing` operators plus the longer paths surfaced by
`recombine`. Reserve selection for a distinct mediator path and a competing driver
of the same target when present; don't label a known intermediate of a complete
path as a separate competitor. Competing drivers/alternative paths are not mutually
exclusive unless evidence actually establishes that. Preserve original predicates,
context assumptions and source hashes. A reviewed competing driver can nominate a
search for a connection from the original question's subject. This is retrieval only;
it neither asserts the connection nor rejects another candidate.

## Cross-domain axis

This version uses the existing CrossDomain named-KB prefix convention (e.g.
`physics-...-p0001`, `biology-...-p0001`, `math` normalized to `mathematics`).
These are namespace hints, not a verified scientific domain classification. A shared
word across namespaces does not imply shared entity identity: keep composed paths
within a namespace. A cross-namespace mapping requires two explicit, exact-spanned
source statements with the same Foundation root predicate and its directed subject
and object role signature, distinct endpoints and distinct namespaces; one pair
must be anchored to the user's goal. Keep each pair's endpoints and evidence
separate. Call existing `reasoning.registry.get('analogical').decide` using four
role-ordered endpoint embeddings from the existing `reasoning_recovery.dense_encoder`
(VectorPrism dense core). No new model, cache, index or remote provider. If no
compatible encoder or nondegenerate finite vectors, report `needs_input` and do not
nominate a node-driven cross-domain hop. A successful review can nominate a peer
continuation query using the peer object's vocabulary and same root relation; its
score is only vector parallelism, not law transfer, entailment, probability, or
identity. Namespace hints never change authorization or force a retrieval filter.
Explicit mathematical constraint joins remain with existing CrossDomain/constraint
verifiers; no arbitrary transfer of units, conditions, or physical laws is allowed.

## Budgets, selection and safety

Existing flags `CPU_LLM_SEMANTIC_NODE`, `CPU_LLM_SEMANTIC_HOPS`,
`CPU_LLM_SEMANTIC_CHAIN` default off. All expansion is request-local shadow-only.
Keep prior two hop rounds, four scoped searches (two per round), twelve extra/forty
combined rows, shared cooperative ten-second deadline. Per round: at most 24 source
statements, 24 frontier paths per generation, 96 distinct path proposals, four
edges per path, six selected candidates plus goal, two cross-namespace mappings,
10 DAG adapter calls over two serial rounds. Review before optional analogical
encoding. Source queries are deduplicated and guard-checked as before. Preserve
proof obligations first, then one vertical target, one horizontal target, one
cross-domain target, then remaining targets. The two remaining search slots can
starve lower-priority axes; receipts distinguish planned targets from executed hops.
Never increase retrieval limits or promise hard preemption of an individual call.
All candidate and mapping evidence is rechecked at the existing SUN shadow boundary;
no promotion, answer modification, index writes, policy/tenant expansion, or global
registry modifications. The ordinary engine's disabled path has no additional calls.

## Validation and release criteria

Prior v0.1 native CI run 50505577450 succeeded. For v0.2, assert four-link exact
causal paths, multiple mediators, competing drivers, source-specific review,
reverse/cycle/qualification exclusion, deterministic repeat, missing-link hop,
namespace isolation, real existing analogical node, invalid/missing encoder,
ACL and evidence tampering. Native control uses independently authored 8 chunks in
two named KBs and the appliance's real dense-core encoder. Preserve the frozen
24 paired baseline contracts and existing proof controls, separately report
independent provider coverage, selected axes and candidate readings. Never count
retrieved chunks, analogical scores or connected paths as answered questions.
Performance of enabled shadow expansion and benefit against equal-budget dense-only
retrieval require separate paired measurements. Goal admission for complex legal
policy prompts, general domain taxonomies, multi-goal reasoning, valid real-world
causal effects, calibrated probabilities and approved executable physical laws remain
open research. No main branch promotion or default changes.

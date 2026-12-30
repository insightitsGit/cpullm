# Conceptual Mathematics Node: Scope, Sources, and Integration Contract

Date: 2026-12-30
Branch: `research/mathematical-problems-engine-design`

## Decision

CPU-LLM needs a distinct **Conceptual Mathematics Node**. The existing `Math Node` is primarily operational: it parses a formal expression, executes a supported computation, and independently checks the result. The existing `Derive Node` performs bounded symbolic rewrites and derivations using cited identities and definitions. Neither should be renamed or overloaded to pretend that it already provides broad conceptual mathematical understanding.

The new node is a source-grounded reasoning path for questions about mathematical meaning, structure, assumptions, relationships, interpretation, and proof ideas. It must not simply execute an expression or paraphrase the nearest retrieved paragraph.

## Three-way responsibility split

| Node | Primary question | Output |
|---|---|---|
| Math Node | What is the exact/approximate result of this well-formed operation? | Computation receipt and independent check |
| Derive Node | Can this statement be transformed or shown using known rules? | Step-by-step derivation receipt with rule provenance |
| Conceptual Mathematics Node | What does this mathematical object or result mean, why does the relationship hold, and what assumptions make it valid? | Structured explanation grounded in definitions, theorems, examples, counterexamples and source evidence |

Mixed questions may deliberately call more than one node. For example, "explain why the derivative of x squared is 2x, then calculate it at x=3" requires conceptual explanation plus an independently checked computation. Routing must not force all mathematical language into the operational Math Node.

## Conceptual node responsibilities

1. **Concept identification:** recognize objects, structures, domains, operations, properties, invariants, and relationships.
2. **Definition grounding:** retrieve formal definitions and distinguish a definition from a theorem, conjecture, heuristic, example, or computational observation.
3. **Assumption tracking:** retain domains, quantifiers, boundary conditions, regularity, independence, nonzero constraints, field characteristics, and other preconditions.
4. **Theorem reasoning:** identify applicable theorem statements and their prerequisites. Do not claim a theorem applies until its assumptions are checked.
5. **Intuition and formal meaning:** explain the intuition separately from the formal statement; do not let an analogy replace a proof.
6. **Examples and counterexamples:** use examples to illustrate a concept and counterexamples to reject overgeneralizations. Label constructed examples as examples, not source facts.
7. **Representation changes:** connect equivalent algebraic, geometric, analytic, combinatorial, probabilistic, and computational views when supported.
8. **Proof support:** produce a proof outline only when the supporting premises and inference steps are available. Delegate symbolic identity checks to Derive and calculations to Math.
9. **Abstention:** say exactly what definition, assumption, theorem, or source is missing. Never fill a missing proof with fluent prose.

## Request classification

The conceptual route should be selected for requests such as:
- "What is a vector space, conceptually?"
- "Why does linear independence matter?"
- "Explain the geometric meaning of an eigenvalue."
- "What is the difference between convergence and uniform convergence?"
- "Under what assumptions does this theorem hold?"
- "Give a counterexample to this claim."
- "How are groups, rings, and fields related?"

Operational route examples:
- "Calculate the determinant."
- "Solve this equation."
- "Differentiate this expression."
- "Find the inverse modulo p."

Derivation route examples:
- "Show this identity."
- "Derive the formula from these assumptions."
- "Prove this expression is divisible by n."

Routing precedence must preserve explicit user intent. A request containing "explain" and an expression is not automatically operational. A request asking for a numerical answer is not automatically conceptual. The node must support an explicit force option for testing, but normal routing should use deterministic request features and must record the reason.

## Knowledge sources and present coverage

The current source of structured mathematical knowledge is the OpenStax-derived file:
`src/cpu_llm/data/derive_kb_openstax_1e.json`.

The checked-in file contains **155 entries from three OpenStax books**:
- Algebra and Trigonometry 1e: 88 entries.
- Precalculus 1e: 30 entries.
- Prealgebra 1e: 37 entries.

Entry types are 70 identities, 21 definition formulas, 31 worked instances, and 33 concepts. This is a useful, licensed starting corpus, not a comprehensive conceptual mathematics library. Its concentration in algebra, trigonometry, precalculus, and elementary arithmetic leaves major conceptual gaps.

The ECDSA corpus is a separate specialist source collection. It contributes finite-field, elliptic-curve, group, modular-arithmetic, signature, nonce, and security concepts. Its statements must retain their individual source and evidence status. The current seven-check Math/Derive verification receipt validates seven specific checks only; it does not certify the whole ECDSA corpus.

## Recommended source expansion

Use a source registry with per-source licensing and provenance checks. Prioritize:

1. **Foundations and proof:** logic, sets, functions, relations, quantifiers, induction, contradiction, equivalence, counterexamples.
2. **Algebraic structures:** groups, rings, fields, vector spaces, linear maps, homomorphisms, quotient structures.
3. **Linear algebra:** span, basis, dimension, rank, null spaces, eigenstructure, diagonalization, inner-product spaces.
4. **Calculus and analysis:** limits, continuity, differentiability, integration, sequences, series, metric spaces, convergence, compactness.
5. **Discrete mathematics:** graphs, trees, combinatorics, recurrence, algorithms, invariants.
6. **Probability and statistics:** random variables, distributions, expectation, conditional probability, independence, estimation, inference.
7. **Geometry and topology:** metric and affine structure, transformations, manifolds, continuity, connectedness, compactness.
8. **Differential equations and optimization:** existence/uniqueness conditions, stability, convexity, constraints, duality.

OpenStax is a strong accessible base for undergraduate exposition and is already used in this repository. It must be supplemented with clearly licensed, authoritative sources for topics outside the existing books. Do not scrape or ingest arbitrary textbooks without verifying rights. For specialist ECDSA, retain standards and primary technical references already represented in the ECDSA source registry; prefer standards and peer-reviewed primary sources over secondary summaries.

## Canonical conceptual knowledge record

Each record should carry:
- stable ID and schema version;
- domain, subdomain, concept, aliases;
- record kind: definition, axiom, theorem, lemma, proposition, proof method, example, counterexample, conjecture, interpretation;
- formal statement with quantifiers and typed variables;
- assumptions, domain, boundary conditions and exceptions;
- intuitive explanation, explicitly marked as intuition;
- dependencies and related concepts;
- proof or derivation outline, when available;
- source title, author/organization, edition/version, section/page, URL/DOI, licence;
- epistemic status: source-stated, formally verified, computationally checked, numeric evidence, conjecture, or unverified;
- verification method and receipt reference;
- links to searchable chunk IDs.

Never store "verified" merely because a source says a claim is true. Source provenance and independent verification are different fields.

## Retrieval and reasoning architecture

- **Retrieval:** lexical + semantic + symbol-aware retrieval, then relationship-graph expansion for definitions, prerequisites, theorem dependencies, and counterexamples.
- **Evidence selection:** require a source-backed definition or theorem for factual conceptual claims. Return source IDs and exact sections.
- **Reasoning:** build a typed concept graph and a small, explicit inference trace. Check theorem preconditions before applying it.
- **Delegation:** call Math for exact operations and Derive for symbolic transformations. Keep the conceptual node responsible for explanation and interpretation.
- **Verification:** independently check formal steps where possible. Label intuition and unverified proof sketches as such.
- **Receipts:** record request class, retrieved concept IDs, assumptions checked, rules/theorems applied, delegated node receipts, unresolved gaps, and final epistemic status.

The conceptual node must be CPU-first and deterministic in routing, retrieval, evidence selection, and verification. An optional language model may help phrase an explanation only after the evidence plan is fixed; it must not invent missing premises or upgrade epistemic status.

## Integration requirements

- Add a distinct conceptual route in `Appliance.ask`, before generic answer realization and without changing Math or Derive semantics.
- Add a dedicated classifier and explicit option, e.g. `conceptual_math=True`, with validation parallel to other specialist options.
- Use the current tenant namespace and caller's allowed-source scope for every retrieval. Do not bypass tenant isolation.
- Preserve shadow/opt-in behavior during initial rollout. Do not make the new route the default until frozen benchmark results justify it.
- Keep operational, derivation, and conceptual receipts separate and auditable.

## Benchmark before promotion

Freeze a conceptual benchmark spanning every phase above. Include:
- definition and distinction questions;
- theorem application with all assumptions satisfied;
- theorem application with one hidden assumption violated;
- intuitive explanation versus formal statement;
- equivalent representations;
- counterexample discovery;
- proof outline with a missing premise;
- ambiguous notation and underspecified domains;
- questions not covered by the KB;
- mixed conceptual + operational and conceptual + derivation tasks.

Measure concept identification, retrieval recall, assumption fidelity, theorem applicability, citation accuracy, counterexample correctness, proof-step validity, calibrated abstention, repeatability, latency, and memory. No promotion based on corpus size or fluent answers alone.

## Immediate implementation sequence

1. Keep the current Math and Derive nodes unchanged.
2. Expand the knowledge source registry and conceptual schema.
3. Implement the conceptual request classifier and evidence-retrieval node.
4. Add a small, auditable concept graph for definitions and prerequisites.
5. Add source ingestion adapters and per-source licensing checks.
6. Freeze the first conceptual benchmark and run it against current retrieval as baseline.
7. Integrate the node behind an explicit option / shadow route; compare against the existing default path.
8. Promote only after benchmark and tenant-isolation checks pass.

## Current status

This document defines the separate conceptual mathematics workstream and the required contract. It does not claim that the Conceptual Mathematics Node has already been implemented or that the full expanded source corpus has been ingested. The existing 155-entry OpenStax-derived corpus and ECDSA research records are the starting assets.

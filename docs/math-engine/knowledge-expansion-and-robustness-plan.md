# Mathematical Knowledge Expansion and Robustness Plan

Status: design baseline; implementation has not started.
Branch: `research/mathematical-problems-engine-design`

## 1. Objective

Expand CPU-LLM's mathematical knowledge so that it can understand, retrieve, transform, solve, and verify difficult problems across major mathematical disciplines.

The objective is not to maximize the number of stored facts. It is to build a traceable mathematical knowledge system whose entries can be applied under explicit assumptions and whose use can be independently checked.

The existing Math Node and Derive Node remain intact. This work adds a structured knowledge layer and progressively connects it to existing reasoning and verification paths. It does not replace the existing solver, retrieval pipeline, SUN, or other reasoning nodes.

## 2. Existing baseline

The branch currently contains:

- An OpenStax-derived KB with 155 entries: 70 identities, 21 definition formulas, 31 instances, and 33 concepts. Its source coverage is concentrated in trigonometry, sequences, elementary arithmetic, factors, multiples, and series.
- A mathematical relations primer covering number/parity and selected open problems: Collatz, Goldbach, Erdős–Straus, and the Riemann hypothesis.
- Curated mathematical representations and definitions in the Derive KB loader, including Euler forms, residues, parity, the division algorithm, induction, factoring, and unit fractions.
- A separate ECDSA mathematical collection with 42 relationship records and an 82-entry ECDSA fact collection. These are specialized cryptographic knowledge, not general mathematics coverage.
- Math Node computation and independent checks, plus Derive Node rule-based transformations and checked derivations.

These assets must be preserved and audited, not overwritten or silently re-labelled.

## 3. Target domain map

The following is the target coverage map. It is a planning taxonomy, not a claim that every topic is currently supported.

| Domain | Required knowledge families |
|---|---|
| Foundations and logic | Sets, relations, functions, quantifiers, proof methods, induction, contradiction, equivalence |
| Arithmetic and elementary number theory | Integers, divisibility, gcd, congruences, primes, modular arithmetic, Diophantine equations |
| Algebra | Equations, inequalities, polynomials, rational expressions, complex numbers, groups, rings, fields |
| Geometry | Euclidean geometry, coordinate geometry, vectors, transformations, constructions, geometric proof |
| Trigonometry | Functions, identities, equations, unit circle, inverse functions, periodicity |
| Calculus | Limits, continuity, derivatives, integrals, series, multivariable calculus |
| Real and complex analysis | Sequences, convergence, metric spaces, differentiation/integration theory, complex functions, residues |
| Linear algebra | Vector spaces, bases, linear maps, matrices, determinants, eigenvalues, inner products |
| Differential equations | ODEs, systems, boundary/initial conditions, qualitative behavior, PDE foundations |
| Discrete mathematics | Graphs, trees, recurrence relations, counting, algorithms, finite structures |
| Combinatorics | Permutations, combinations, generating functions, inclusion-exclusion, extremal methods |
| Probability and statistics | Probability spaces, random variables, distributions, estimation, testing, regression, uncertainty |
| Optimization | Convexity, linear/nonlinear optimization, constrained problems, numerical methods, duality |
| Topology | Metric/topological spaces, continuity, compactness, connectedness, homeomorphisms |

## 4. Knowledge-entry contract

Every reusable knowledge item must use a versioned schema and include, where applicable:

- Stable identifier and schema version.
- Domain, subdomain, concept, and searchable aliases.
- Entry type: definition, axiom, theorem, lemma, identity, method, representation, example, counterexample, or conjecture.
- Formal statement and machine-readable representation when possible.
- Variables, types, domains, assumptions, side conditions, and exceptional cases.
- Dependencies: prerequisite concepts, cited results, and related representations.
- Source metadata: author or institution, title, edition/version, section/page, URL or stable source identifier, licence, and retrieval date.
- Verification status and method: exact proof/check, trusted citation only, numerical evidence, or unverified.
- Scope limitations and known counterexamples.
- Provenance separating source-derived content from maintainer-curated content.

A conjecture must never be represented as an established theorem. A numerical check must never be labelled a proof. A cited theorem that the engine has not independently proved must say so.

## 5. Architecture

Keep content, retrieval, reasoning, and verification as separate responsibilities:

1. **Source and provenance layer**: ingest approved textbooks, lecture notes, reference works, and reviewed research sources; retain licences and source locations.
2. **Canonical concept layer**: normalize terminology, aliases, symbols, types, and prerequisite relations without erasing the original source wording.
3. **Formal knowledge layer**: store definitions, assumptions, theorems, rules, methods, examples, and counterexamples in typed records.
4. **Relationship graph**: connect concepts, prerequisites, equivalent representations, theorem dependencies, and applicable methods.
5. **Retrieval layer**: combine lexical, semantic, symbol-aware, and graph-neighbour retrieval. Preserve source identity and avoid treating duplicated passages as independent evidence.
6. **Reasoning layer**: route applicable knowledge to Derive, Math, and future domain-specific reasoners. Search must be bounded and deterministic where feasible.
7. **Verification layer**: use independent checkers appropriate to the claim: symbolic identity checking, exact arithmetic, proof certificates, theorem-prover evidence, interval arithmetic, or explicitly labelled numerical checks.
8. **Receipt layer**: record retrieved entries, assumptions, transformations, checks, budgets, and final status so results can be replayed and audited.

The knowledge layer must not make an unsupported claim true merely because a retrieved passage resembles the question.

## 6. Expansion order

Build breadth in dependency order rather than adding advanced topics as disconnected islands.

### Phase A — foundations and core algebra
- Mathematical language, sets, functions, relations, quantifiers.
- Proof techniques and induction.
- Rational, real, and complex numbers.
- Equations, inequalities, polynomials, factorization.
- Divisibility, primes, congruences, gcd, modular arithmetic.

### Phase B — geometry, trigonometry, and linear algebra
- Euclidean and coordinate geometry, vectors and transformations.
- Trigonometric functions, identities, equations, and representations.
- Vector spaces, matrices, linear maps, systems, eigenvalues and inner products.

### Phase C — calculus and analysis
- Limits, continuity, derivatives and integrals.
- Sequences, infinite series and convergence.
- Multivariable calculus and vector calculus.
- Real and complex analysis foundations.

### Phase D — discrete and applied mathematics
- Counting, combinatorics, graph theory and recurrence relations.
- Probability, distributions, statistics and inference.
- Differential equations.
- Optimization and numerical analysis.

### Phase E — advanced structures
- Abstract algebra, topology, measure/probability foundations, advanced number theory, and selected specialist topics.

Each phase must define prerequisite coverage and acceptance tests before ingestion begins.

## 7. Verification and benchmark policy

For each domain, freeze a benchmark before tuning retrieval or reasoning. Include:

- Straightforward and difficult solvable problems.
- Multi-step problems requiring more than one concept.
- Problems requiring a change of representation.
- Boundary cases and hidden assumptions.
- False statements and counterexamples.
- Ambiguous or underspecified prompts.
- Out-of-domain and open-problem controls.
- Problems with multiple valid solution paths.

Report at least:

- Correct and independently verified.
- Correct but only numerically checked.
- Incorrect published answers (target: zero).
- Correct abstentions.
- Solvable problems incorrectly refused.
- Retrieval recall for required knowledge.
- Assumption/condition handling accuracy.
- Provenance and citation accuracy.
- Runtime, memory, and deterministic replay results.

A domain is not accepted based on entry count. It is accepted only when its frozen benchmark meets agreed thresholds and no known unsafe failure is hidden by an aggregate score.

## 8. Immediate implementation sequence

1. Audit every existing mathematical source, manifest, corpus, and ingestion receipt on this branch. Distinguish repository files from live database availability.
2. Produce a coverage matrix mapping existing entries to the target taxonomy, with duplicates, missing prerequisites, weak provenance, and unsupported formalizations identified.
3. Define and test the canonical knowledge schema using a small representative set from different domains.
4. Build source adapters and provenance-preserving ingestion; do not bulk-ingest unreviewed text.
5. Add domain-specific retrieval and condition-aware rule application.
6. Create frozen benchmarks and independent checkers for each expansion phase.
7. Expand one phase at a time, retaining all existing assets and comparing against the unchanged baseline.

## 9. Non-goals and safeguards

- Do not claim universal mathematical problem-solving.
- Do not treat an LLM-generated explanation as mathematical verification.
- Do not silently promote conjectures, heuristics, sampled checks, or cited-but-unproved claims to theorem status.
- Do not replace the current Math Node or Derive Node as part of the knowledge expansion.
- Do not change SUN's shadow-mode or integration safety constraints.
- Do not merge this research branch into main until the design, implementation, and benchmark evidence are reviewed.

## 10. Definition of done

The system is considered robust only when it can identify the mathematical structure of a problem, retrieve the relevant concepts and conditions, choose an appropriate method, produce a checkable result or derivation, and abstain with a precise reason when evidence or verification is insufficient. Coverage, correctness, and reliability must be demonstrated per domain, not inferred from the size of the corpus.

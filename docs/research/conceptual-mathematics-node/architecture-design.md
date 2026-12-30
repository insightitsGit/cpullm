# Combined Mathematical Meta-Node — Architecture and Control-Flow Design

**Status:** Proposed architecture, implementation phase 1  
**Branch:** `research/mathematical-problems-engine-design`  
**Date:** 2026-12-30  
**Depends on:** [Goals and scope specification](goals-and-scope-spec.md)

## 1. Intent

Build a graph-governed mathematical problem-solving algorithm that decomposes a problem, explores multiple reasoning scenarios, and coordinates existing CPULLM nodes. It is not a replacement for the conceptual or operational mathematical nodes. It is the controller that makes them cooperate.

The combined node is intended to support the larger ECDSA research goal by improving problem decomposition, mathematical understanding, candidate generation, computation, and verification.

## 2. Core model

Every request enters one control graph. The graph contains specialist sub-nodes and control loops. The system selects a starting scenario, executes its ordered path, and rotates to alternative scenarios when the current path cannot resolve the problem.

The initial scenario families are:

1. **Conceptual-first:** decompose and interpret the problem; use SUN for logical and relation checks where needed; then use operational mathematics.
2. **Operational-first:** attempt a bounded exact mathematical operation early; use conceptual analysis and SUN to inspect assumptions, interpretation, and the result.
3. **SUN/logical-first:** use SUN to inspect logical structure, constraints, and relationships; then conceptual and operational nodes.
4. **Frontier-assisted:** use Frontier to propose possible conceptual connections or hypotheses; treat every such contribution as unverified; then check with conceptual reasoning, SUN, and operational mathematics.
5. **LLM-assisted:** optionally request an LLM proposal, explanation, or critique; treat it as an untrusted contribution and pass it through the same CPU-LLM checks.

These are scenarios in one graph, not independent answers. A scenario is a different traversal order over shared specialist nodes. The actual existing node APIs must be mapped during integration; the design does not assume SUN or Frontier has an interface it does not expose.

## 3. Randomized start and rotation

For each problem, the controller:
- determines which scenario families are applicable;
- selects a starting scenario at random;
- executes that scenario within shared resource budgets;
- records each stage's result and why the scenario succeeded or failed;
- if unresolved, rotates through the remaining applicable scenarios in a randomized order;
- stops only when a result meets the acceptance contract, the budget is exhausted, or all scenarios have been tried.

The selected order and random seed must be recorded in the execution receipt. A caller-supplied seed makes a run reproducible. Production runs without a supplied seed may choose a fresh start, but must record the actual order so the run can be replayed.

Randomness selects the exploration order only. It must never weaken verification, change mathematical facts, or allow a low-confidence result to be published.

## 4. Shared graph nodes

### 4.1 Decomposition and conceptual understanding

The decomposition stage expands the original problem into smaller subproblems. Each subproblem should carry:
- a stable identifier and parent identifier;
- a precise statement and normalized representation where available;
- definitions, symbols, variables, domains, units, and assumptions;
- dependencies on other subproblems;
- the expected kind of result;
- proof or verification obligations.

The conceptual node interprets each subproblem individually and identifies relevant mathematical concepts and relationships. The controller then maintains the dependency graph between subproblems so that a locally valid result is not mistaken for a complete solution.

### 4.2 Operational mathematics

The operational node performs the applicable exact or approximate computation, symbolic derivation, or supported mathematical procedure. It must return its own verification information and limitations. A computation is not automatically a proof of a broader conceptual claim.

### 4.3 SUN logical reasoning

SUN is available as a logical reasoning and relationship-validation specialist when a subproblem needs logical structure, premise checking, relation tracing, or consistency analysis. SUN contributes a result and trace; the meta-node remains responsible for deciding whether that contribution satisfies the current proof obligation.

### 4.4 Frontier

Frontier may propose candidate connections or hypotheses when the current problem benefits from broader exploration. Frontier output remains explicitly unverified. It cannot directly satisfy a proof obligation or be promoted to a fact.

### 4.5 Optional external LLM

An external LLM may contribute candidate interpretations, decompositions, alternative approaches, or critiques. Its output is advisory and untrusted. It cannot publish a final result, change the KB, override a failed deterministic check, or mark a claim as proven.

### 4.6 Knowledge-base validation

A separate KB loop is part of the control graph. For the original problem and its decomposed subproblems, it checks whether the relevant knowledge base is suitable:
- topic and concept coverage;
- relevant definitions, identities, relations, and conditions;
- source provenance and namespace authorization;
- ambiguity, contradictions, and missing premises;
- whether retrieved records actually support the intended use.

If the KB is incomplete or ambiguous, the controller may perform bounded retrieval expansion and validate again. If the required material remains unavailable, it records the gap and either proceeds only with self-contained mathematics or abstains from knowledge-dependent claims. It must not invent a missing fact.

## 5. Proposed graph flow

```mermaid
flowchart TD
    A[Problem input] --> B[Guard and classify]
    B --> C[Decompose into subproblems]
    C --> D[KB validation loop]
    D -->|ready or self-contained| E[Select applicable scenario]
    D -->|gap| F[Expand retrieval / inspect coverage]
    F --> D
    D -->|budget exhausted or unresolved premise| Z[Report gap / abstain]
    E --> G[Random starting scenario]
    G --> H[Run scenario path]
    H --> I[Aggregate subproblem results]
    I --> J[Independent verification and proof obligations]
    J -->|verified| K[Assemble result and receipt]
    J -->|failed / unresolved| L[Rotate to next scenario]
    L -->|scenarios remain| H
    L -->|none remain| M[Partial / unresolved report]
    K --> N[Publish with status and provenance]
    M --> N
```

The scenario path itself may invoke decomposition, conceptual interpretation, SUN, operational mathematics, Frontier, and optional LLM contributions in different orders. All applicable sub-node outputs are recorded in a common problem context.

## 6. Control-loop contracts

### 6.1 Decomposition contract

Input: original problem and request constraints.

Output: a dependency-aware set of subproblems and explicit assumptions. Decomposition must preserve the original objective. If a split changes the problem or loses a condition, the controller must detect or flag it.

### 6.2 KB loop contract

Input: original problem, subproblems, and authorized namespace.

Output: a coverage report with `ready`, `partial`, `ambiguous`, or `missing` status; matched source IDs; relevant definitions/relations; unresolved terms; and any retrieval expansion performed.

The loop is bounded by configured rounds, time, and retrieval budgets.

### 6.3 Specialist contract

Each specialist receives the same immutable problem identity plus the current structured context. It returns:
- node name and schema version;
- status: `contributed`, `not_applicable`, `failed`, or `budget_exhausted`;
- structured output;
- assumptions and limitations;
- evidence/provenance references where applicable;
- elapsed time and budget use.

A specialist contribution is not a final answer.

### 6.4 Verification contract

The verification stage checks each subproblem and the assembled result against its explicit obligations. A publishable result requires a successful verification receipt. The receipt identifies the verification method and strength: exact proof/check, bounded numerical check, probabilistic test, source-backed inference, or unverified hypothesis.

Only a check appropriate to the claim may authorize its status. Numeric agreement cannot establish a universal identity. A Frontier or LLM hypothesis cannot be labelled proven without a separate proof or authoritative evidence.

## 7. Failure and rotation policy

A scenario is considered unresolved if a required specialist fails, the result is incomplete, an assumption remains ambiguous, a proof obligation fails, or the independent verifier cannot confirm the claim.

On failure:
1. preserve all useful intermediate results and the failure reason;
2. do not promote an unverified candidate;
3. rotate to another applicable scenario;
4. avoid repeating an identical expensive attempt unless new context or a changed strategy justifies it;
5. share the global time, node-call, memory, and retrieval budgets across scenarios.

A scenario failure is not necessarily a failure of every node it used. The receipt must identify the failing stage.

## 8. Result states

The public result should distinguish at least:
- `verified_exact`: exact mathematical or logical verification passed;
- `verified_source_backed`: claim is directly supported by authorized source evidence;
- `verified_approximate`: only a stated numerical or probabilistic check passed;
- `partial`: useful partial work exists but required obligations remain;
- `unresolved`: no scenario established a supported answer;
- `needs_clarification`: the input is materially ambiguous;
- `unsupported`: no supported procedure is available.

No status may overstate the strength of the underlying check.

## 9. Execution receipt and observability

Every run should produce a replayable receipt containing:
- request and problem IDs;
- normalized problem and decomposition tree;
- applicable scenarios, selected start, seed, and actual traversal order;
- KB coverage results, retrieval rounds, and source references;
- every node invoked, schema version, status, duration, and budget use;
- subproblem dependencies and intermediate outputs;
- failed checks, counterexamples, and fallback reasons;
- final verification method, strength, and status.

Sensitive data and credentials must never be included in receipts.

## 10. Implementation plan

### Phase 1 — Orchestration core

Implement a standalone, testable controller with:
- scenario registry and randomized/reproducible rotation;
- specialist adapter contracts;
- bounded KB validation/retrieval loop;
- global budget accounting;
- strict result acceptance and an execution receipt.

Keep adapters injectable. This permits unit testing without pretending every specialist is already wired.

### Phase 2 — Existing-node adapters

Audit and connect the actual conceptual, operational Math, Derive, SUN, Frontier, and optional LLM interfaces. Do not guess interfaces. Record unsupported adapters explicitly.

### Phase 3 — Decomposition and subproblem execution

Implement the dependency-aware decomposition representation and run subproblems through applicable scenarios while preserving the original objective and shared assumptions.

### Phase 4 — Comparative benchmark

Compare conceptual-only, operational-only, SUN-assisted, and combined paths on a frozen benchmark. Measure correctness, verification strength, coverage, justified abstention, false acceptance, runtime, and resource use. The false-acceptance target is zero.

### Phase 5 — ECDSA research application

Use the node to investigate ECDSA questions and candidate algorithms. Keep hypotheses, derivations, code experiments, and proven claims separately labelled.

## 11. Safety and integration boundaries

- Remain on the research branch; do not change `main` or default routing in this phase.
- Preserve existing Math, Derive, SUN, and Frontier nodes.
- Never write generated hypotheses into the authoritative KB as facts.
- Never allow external LLM output to bypass CPU-side checks.
- Keep tenant and namespace authorization on every retrieval path.
- Use explicit resource limits and stop work cleanly on budget exhaustion.
- Do not claim the combined node is ready for ECDSA research until adapters, end-to-end tests, and comparative benchmarks establish that it works.

## 12. Open design decisions

The first implementation should not silently decide:
- the final node name and public API;
- exact decomposition algorithm and stopping criterion;
- how scenario applicability is scored;
- whether scenario randomization is uniform or weighted;
- which specialist sequence is optimal for each mathematical problem class;
- how multi-subproblem proofs compose;
- which SUN interface and branch version should be integrated;
- when LLM assistance is enabled and what data it may receive;
- benchmark thresholds for promotion.

The default prototype uses uniform random selection among applicable scenarios, with a recorded seed/order and deterministic replay support. Weighted or context-aware selection can be evaluated later against the uniform baseline.

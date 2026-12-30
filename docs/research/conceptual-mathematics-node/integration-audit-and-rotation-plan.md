# Mathematical Meta-Node — Integration Audit and Rotating Implementation Plan

**Date:** 2026-12-30  
**Branch:** `research/mathematical-problems-engine-design`  
**Status:** Initial API audit complete; adapter implementation next  
**Related:** [Architecture design](architecture-design.md)

## 1. Decision

Do not select one specialist as the sole first integration or make any existing node the default. Keep the scenario registry and adapter boundary open. Integrate in short, rotating slices, with each slice covering one operational path, one conceptual/logical path, and the shared verification/receipt contract. This allows evidence from all paths to influence the next iteration.

The runtime scenario rotation and the engineering implementation rotation are separate:
- Runtime rotation selects among applicable, fully wired scenarios for each problem.
- Engineering rotation alternates implementation and tests across adapters so no specialist is prematurely privileged.

## 2. Existing API findings

### 2.1 Operational Math

- Module: `src/cpu_llm/math_node.py`
- Main entry: `execute_math(app, message, problem, options=None, strict=False)`
- Lower-level pure functions: `classify`, `solve_problem`, `run_with_budget`.
- The node has allow-listed parsing, bounded execution, independent verification, and explicit statuses: computed, computed_approximate, partial, unverified, unsupported, needs_clarification.
- Exact and approximate checks are distinguished. A failed check suppresses the answer.
- Integration implication: preserve its native receipt and status. Do not reduce every non-error response to a generic success.

### 2.2 Derive

- Module: `src/cpu_llm/derive_node.py`
- Main entry: `execute_derive(app, message, problem, options=None, strict=False)`
- Pure entry: `derive(problem, kb=None, rules=None, seconds=..., max_states=..., reframe=True)`
- Derive loads its curated/textbook rule KB, cites derivation steps, checks each rewrite, and can return derived, refuted, incomplete, or needs_clarification.
- Integration implication: Derive is not interchangeable with numerical Math. It is a proof/rewriting route and should be a separate operational specialist with its own acceptance mapping.

### 2.3 SUN

- Module: `src/cpu_llm/semantic_understanding_node.py`
- Public standalone entry: `run_semantic_understanding(app, message, context, provider=None)`
- It is opt-in and gated by `CPU_LLM_SEMANTIC_NODE=1`. It requires a real `CallerContext` for the same tenant with non-empty authorized source scope.
- Its scenario parser and provider are oriented around source-backed logical scenarios; the candidate boundary replays proof evidence and checks source IDs, hashes, spans, and scope.
- It is not a generic symbolic-math solver. A request that does not fit SUN's scenario grammar or evidence contract should be marked not applicable, not forced through SUN.
- Integration implication: the adapter must pass the authenticated caller context and preserve SUN's shadow/no-promotion semantics. No synthetic or broadened caller scope.

### 2.4 Frontier

- Module: `src/cpu_llm/frontier.py`
- Main engine is invoked through the compound `FrontierNode` and `execute_frontier`; it searches a scoped snapshot and returns hypotheses.
- Every candidate remains `UNVERIFIED_HYPOTHESIS`, with promotion blocked and no index write. Strict evidence mode disables it.
- Integration implication: Frontier can propose candidate approaches or lemmas, but cannot satisfy a proof obligation. Its output must go to a checker such as Derive/Math/SUN, and may be rejected.

### 2.5 Conceptual Frontier

- Module: `src/cpu_llm/conceptual_frontier.py`
- Pure pilot: `run_pilot(topic, rows, encode, limits)`; appliance entry: `Appliance.conceptual_frontier(topic, caller, as_of, limits, strict_evidence)`.
- It requires an already authorized retrieval snapshot and encoder. It performs analogy → abduction → argumentation and returns advisory, unverified candidates.
- Integration implication: this is a bounded concept-expansion aid, not the general conceptual decomposition node described in the design. Do not label it as a full conceptual interpreter.

### 2.6 Existing compound orchestrator

- Modules: `src/cpu_llm/compound/orchestrator.py`, `planner.py`, and `engines/cpu_nodes.py`.
- The compound orchestrator already authenticates the caller, resolves policy budgets, decomposes requests, builds a plan, executes typed node envelopes, and arbitrates receipts.
- The registered Math, Derive, and Frontier engines already have typed engine contracts.
- Integration implication: before building a parallel production orchestration stack, evaluate whether the research meta-node should call existing typed engines or remain a research-only controller that composes the pure specialist APIs. Avoid bypassing caller scope, feature flags, or policy ceilings.

## 3. Integration matrix

| Capability | Existing implementation | Current readiness | Key constraint |
|---|---|---|---|
| Exact/approximate calculation | Math node | Adapter-ready | Preserve independent-check strength |
| Symbolic derivation/proof | Derive node | Adapter-ready | Preserve cited steps, refutation, and incomplete status |
| Logical/source semantics | SUN | Conditional | Authenticated source scope and scenario grammar |
| Hypothesis discovery | Frontier | Conditional | Unverified only; no promotion |
| Concept expansion | Conceptual Frontier | Conditional | Authorized snapshot plus encoder |
| General problem decomposition | Meta-node prototype only | To implement | Must preserve dependencies and original objective |
| KB suitability loop | Meta-node prototype contract | To integrate | Must use authorized sources and bounded retries |
| Optional LLM proposal | External gateway / Derive assist | Conditional | Advisory only; CPU-side verification required |

## 4. Rotating engineering implementation

Use a repeating three-part cycle rather than completing one node end-to-end before looking at the others:

### Cycle A — Operational slice
1. Add and test Math adapter behavior and receipt normalization.
2. Add and test Derive adapter behavior and receipt normalization.
3. Confirm exact, approximate, refuted, partial, unsupported, and clarification states remain distinct.

### Cycle B — Logical/conceptual slice
1. Add SUN adapter behind its real enablement and CallerContext requirements.
2. Add Frontier adapter with explicit unverified-hypothesis output.
3. Add Conceptual Frontier adapter only when an authorized snapshot and encoder are supplied.
4. Test not-applicable and unavailable behavior rather than fabricating successful contributions.

### Cycle C — Graph and KB slice
1. Connect decomposition and subproblem dependency records.
2. Connect the KB coverage/expansion loop to the actual authorized math KB and its source provenance.
3. Exercise alternate scenario orderings and fallback behavior.
4. Verify the final assembled result independently and record the full execution receipt.

Repeat A → B → C, using failures and benchmark data to decide what to improve next. Runtime random rotation remains limited to scenarios whose required adapters are actually available and applicable.

## 5. Required adapter semantics

Every adapter must return a normalized envelope containing:
- `status`: `contributed`, `not_applicable`, `failed`, `budget_exhausted`, or `not_configured`;
- `native_status`: original specialist status without loss;
- `result`: native receipt or result;
- `verification_strength`: exact, source-backed, approximate, probabilistic, none, or not-applicable;
- `evidence_refs`: source/rule IDs where supplied;
- `assumptions` and `limitations`.

A specialist's native status must never be promoted merely to fit the meta-node's generic status. For example, a Derive `refuted` result is valuable and must be retained as a counterexample, not treated as a generic adapter failure. A Math `computed_approximate` result is not exact. Frontier hypotheses remain unverified.

## 6. Benchmark and promotion gates

Before considering a production route:
- compare each specialist alone against the combined graph on a frozen set of mathematical and logical problems;
- measure exact correctness, proof/source validity, false acceptance, justified abstention, coverage, latency, and CPU/memory use;
- include malformed, ambiguous, false-claim, missing-KB, and adversarial-scope cases;
- require zero false acceptance in the test suite;
- preserve a reproducible random seed and complete receipts.

No merge to `main`, default routing change, or claim of superiority is authorized by the initial six orchestration unit tests. Those tests validate only the controller mechanics with injected fake handlers.

## 7. Immediate next implementation increment

Implement a specialist adapter module with explicit native-status mapping for Math and Derive first, while defining guarded SUN/Frontier/Conceptual Frontier adapter contracts. Then add tests for native-status preservation and not-applicable behavior. This is the smallest safe step that starts real integration without locking the architecture to one path.

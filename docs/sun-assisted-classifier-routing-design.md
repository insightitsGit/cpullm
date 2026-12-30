# SUN-assisted semantic classification and node routing

Status: proposed integration design, research branch only.
Branch: `research/sun-main-integration`
Default behavior: unchanged; SUN remains shadow-only until benchmark and safety gates pass.

## 1. Objective

Improve the engine's understanding of a request before selecting specialist capabilities, without replacing the existing classifier, routing contract, graph, or node implementations.

The integration separates two responsibilities:

- **Semantic interpretation (SUN):** compile the user's request into a typed, inspectable representation of what is being asked.
- **Execution planning (existing classifier and routing contract):** decide which existing capabilities are requested, permitted, and executed, and in what order.

SUN may propose semantic signals. It does not grant permission, override guards, authorize API options, or directly invoke nodes.

## 2. Current architecture

There is no single universal classifier. The normal request path coordinates several stages:

1. Caller/source scope checks and raw-prompt PrismGuard.
2. Response-mode classification and prompt interpretation.
3. Clarification, reference resolution, and normalization.
4. Request planning and specialist/format trigger computation.
5. The graph's authoritative flag contract and optional-node order.
6. Actual graph execution, final assessment, and post-processing.

Relevant existing modules:

- `classifier.py`: specialist seeds and trigger reasons.
- `compound/intent.py`: task decomposition and task-level intent labels.
- `prompt_intent.py`: six semantic retrieval-channel cues.
- `response_policy.py`: response mode, format, and budget classification.
- `request_planner.py`: task decomposition and dependencies.
- `flag_contract.py`: authoritative flag-to-consumer mapping, holds, and optional-node order.
- `pipeline.py`: orchestration and actual graph invocation.
- `semantic_understanding_node.py`: existing opt-in, post-engine shadow specialist and receipt validation.

These components are related but not interchangeable. In particular, channel activation is not node selection, a specialist candidate is not permission to execute, and a requested flag is not proof that its node ran.


## 2A. Implementation boundary discovered during repository audit

The existing `src/cpu_llm/semantic_understanding_node.py` is **not** the pre-routing semantic compiler described in this proposal. Its current integration has two distinct entry points:

- `Appliance.semantic_understanding(...)` runs the trusted standalone specialist and returns a read-only shadow receipt.
- `attach_semantic_understanding(...)` is called near the end of `Appliance.ask()`, after ordinary response finalization and any authorized fallback. It is eligible only for a narrow subset of unresolved, non-specialist turns. It does not participate in the initial request planner, trigger computation, or graph-node selection.

The existing node's receipt validation, source-scope checks, proof replay, promotion block, and `index_write=False` invariants must remain intact. It must not be repurposed as a routing classifier or moved earlier in the pipeline merely to satisfy this design.

Accordingly, the proposed typed request compiler is a **new, separate component** until the repository demonstrates an existing implementation with that exact contract. It must consume the already-admitted and normalized request, produce a deterministic typed interpretation without source retrieval or mutation, and return no execution authority. The routing adapter may consume only that validated interpretation and may only propose registered capabilities. The existing SUN specialist remains a separate post-engine evidence/verification path.

This means the current repository is at the design stage for SUN-assisted routing: the semantic request schema, compiler, adapter, executable benchmark, and routing comparison have not yet been implemented. Existing SUN proof/receipt tests are not evidence that these routing components exist.

## 2B. Required implementation sequence

1. Specify and validate a versioned semantic-request schema independently of the current post-engine SUN receipt schema.
2. Implement a deterministic, side-effect-free compiler interface with explicit abstention for ambiguity, unsupported scope, and malformed input. Do not call the existing retrieval/proof provider from this interface.
3. Implement a versioned mapping from validated semantic intents to registered capability candidates. It may not create API options or bypass `FLAG_BINDINGS`, guard, ACL, strict-evidence, holds, or node-level authorization.
4. Add unit tests for negation, quoted/fenced text, capability mentions, conditionals, exceptions, modality, quantifier scope, passive roles, temporal scope, compound dependencies, ambiguity, malformed receipts, and determinism.
5. Build the offline three-arm benchmark before adding any pre-routing pipeline hook. First compare the compiler and mapping in isolation against a frozen, adjudicated corpus.
6. Only after offline acceptance, add a feature-flagged shadow observation point after admission/normalization and before existing trigger evaluation. It must not modify the request, flags, graph, answer, or source index.
7. Consider assisted routing only after a separate approval and a second set of tests proving that the existing flag contract remains the sole execution authority.

## 3. Proposed SUN semantic output

SUN should produce a versioned semantic request representation. The initial schema should be conservative and explicit:

- `tasks[]`: atomic task identifiers and original source spans.
- `intent`: normalized semantic intent, not a hard-coded node name.
- `entities[]`: entity text, normalized reference when resolvable, and source span.
- `relations[]`: predicate, arguments, direction, polarity, modality, and confidence/status.
- `conditions[]`: antecedents, exceptions, and conditional scope.
- `quantifiers[]`: scope and quantity semantics.
- `temporal_scope`: explicit time constraints only.
- `dependencies[]`: task-to-task dependencies.
- `ambiguities[]`: unresolved references or competing interpretations.
- `evidence_requirements`: source-grounding and verification requirements.
- `provenance`: schema version, source spans, deterministic compiler version, and diagnostics.

The representation must preserve negation, modality, quantifier scope, passive roles, temporal modifiers, exceptions, and conditional direction. Missing or ambiguous information must remain unresolved rather than being silently filled in.

The semantic output is a proposal/diagnostic record. It is not a proof, factual answer, authorization, or execution receipt.

## 4. Integration boundary

Proposed request flow:

```text
Raw request
  -> existing caller/source scope and PrismGuard admission
  -> existing normalization, clarification, and request planning
  -> SUN semantic compilation (shadow mode first)
  -> existing trigger/classifier evaluation
  -> deterministic merge of eligible semantic signals with existing trigger reasons
  -> flag_contract authorization, holds, and canonical optional order
  -> existing graph nodes and specialist implementations
  -> existing evidence checks, final assessment, and response rendering
```

The merge layer may add a candidate trigger only when all of the following hold:

1. SUN returns a schema-valid, deterministic interpretation.
2. The semantic interpretation maps to an already registered capability in `FLAG_BINDINGS`.
3. The mapping is explicit, versioned, and covered by positive and negative tests.
4. The user request actually asks for that capability; topic mentions, quoted text, examples, and negated instructions do not count.
5. Existing API option validation, PrismGuard, access scope, strict-evidence, delivery holds, and node-level checks still permit execution.

Existing explicit caller options retain their current semantics. SUN cannot create privileged options such as payment, authority, account, session, or stateful controls.

## 5. Authority and precedence

- PrismGuard and source-scope checks remain first and authoritative.
- Explicit validated API controls remain authoritative.
- Existing node permission and hold checks remain authoritative.
- The existing `flag_contract.py` remains the only execution-order authority.
- SUN can supply semantic evidence to clarify intent, but cannot bypass a negative trigger or an execution hold.
- If SUN conflicts with the existing classifier, shadow mode records the disagreement. During any later assisted phase, conservative policy wins: do not activate a node solely from a disputed interpretation.
- Compound tasks are planned per child. A parent-level interpretation must not collapse child-specific scope, time, permissions, or dependencies.

## 6. Rollout stages

### Stage A: shadow observation

Run SUN after existing admission/normalization at the agreed safe boundary. Record its semantic output and the existing classifier's decision. Do not change flags, node execution, public answer, evidence, or source index.

### Stage B: offline assisted-routing evaluation

Replay a frozen, versioned prompt set through:
- existing classifier and router;
- SUN semantic compiler alone;
- deterministic SUN-to-existing-capability mapping in simulation.

Compare intended capabilities, false activations, missed activations, compound-task coverage, and execution-order validity. This stage does not change live execution.

### Stage C: opt-in assisted routing

Only after acceptance, allow a feature-flagged route to add narrowly mapped candidate triggers. Keep the existing flag contract and node-level authorization in charge. Preserve a kill switch and shadow receipts.

### Stage D: default-route consideration

No default-route change is implied by this design. It requires independent held-out evaluation, end-to-end application-path results, latency/resource measurements, safety review, and explicit approval.

## 7. Safety and invariants

The following must remain true:

- No SUN output can override a guard block, source ACL, tenant boundary, or strict-evidence policy.
- No SUN output can authorize a specialist or stateful API option.
- No unverified hypothesis becomes a fact or a proof.
- No source index or knowledge-base writes occur in shadow or evaluation modes.
- Evidence references remain scoped to the current authorized retrieval and retain exact quote/span/hash validation.
- Existing fixed graph nodes, specialist contracts, and optional-node order remain unchanged.
- Public responses remain byte-for-byte or contract-equivalent in Stage A.
- Failures, timeouts, malformed output, ambiguity, or non-determinism fail closed to the existing route.

## 8. Required observability

For each request/child, retain a privacy-safe diagnostic record containing:

- existing trigger reasons and requested flags;
- SUN schema/version and semantic task count;
- SUN-to-capability candidate mapping and mapping version;
- disagreements and rejection reasons;
- actual `routing.executed_nodes` and `routing.post_stages`;
- elapsed time and bounded resource measurements;
- whether the run was shadow, simulated, or opt-in assisted.

Do not store raw source passages or expand the diagnostic receipt with private source content.

## 9. Acceptance criteria

Before Stage C:

1. All existing classifier, flag-contract, guard, access, and pipeline regressions pass.
2. The benchmark reports per-class precision, recall, F1, false activation rate, and missed activation rate.
3. Explicit negation, quotation, examples, topic mentions, modality, quantifiers, passive voice, temporal scope, exceptions, and compound dependencies are represented in the evaluation.
4. SUN-assisted routing does not increase unauthorized execution, false proof, or evidence-integrity failures.
5. Actual execution traces agree with the simulated plan and canonical order.
6. Determinism is measured with repeated runs.
7. Latency and resource overhead are reported separately from accuracy.
8. Any baseline regression is explained and accepted explicitly; aggregate accuracy alone is insufficient.

## 10. Non-goals

This design does not replace `specialist_plan`, `request_planner`, `flag_contract`, the graph, or specialist implementations. It does not merge Frontier hypothesis discovery into SUN. Frontier remains a hypothesis-discovery capability; SUN handles semantic compilation and verification of the request/source relationship.

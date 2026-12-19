# Semantic Understanding Node (SUN) — integration specification v0.1

Status: research implementation, opt-in and shadow/advisory by design. Parent: `7230232402ad6801d0a5a1107f40be1fd547f5a1`, relational isolation run 50456863688. This supersedes the proposed mandatory semantic compiler handoff, not the existing CPU-LLM reasoning contracts.

## 1. Decision and evidence

Keep reviewed policy, ordinary retrieval and reasoning, proof specialists, all 18 conceptual reasoning nodes, PrismGuard, VectorPrism, PrismCortex, and PrismShine as they are. Add Semantic Understanding as an orchestration capability, **not a nineteenth logical method**. The previously experimental scenario route had intercepted requests before the original engine. In the new mode, the original engine runs first. The semantic node can supply additional candidate structures when a complete answer is not established.

The 18/24 historical result was from an already-reviewed policy workflow, not an identical automatic extraction replay. The automatic path achieved 0/24 even when all annotated evidence was supplied for 23 questions; one question lacked annotated evidence. No logical node was reached by that compiler; 506 distinct source spans were rejected. In evaluation-only annotated inputs, the existing deductive verifier found two direct entailments and five hypothetical entailments across four further cases, sometimes for narrower subgoals. This is diagnostic evidence, not a change in production answer accuracy.

## 2. Numbered data flow

1. Existing authentication, PrismGuard, source visibility and request planning run normally. Explicit specialists, strict evidence, reviewed policy, compound or stateful requests retain ownership.
2. Existing document ingestion, vector retrieval, ordinary engine and existing recovery/verification complete. No extra embedding, retrieval, model or proof evaluation is required when the new node is disabled.
3. For an eligible unresolved, stateless, non-specialist decision scenario, the semantic-node dispatcher runs once *after* existing inference augmentation. It does not intercept the initial query. When the flag is on, suppress the old experimental early scenario route. Do not retry denied, conflicting, clarified, unavailable, budget-expired or completed results. The legacy experiment is retained for isolated CI replay with the new flag off.
4. Reuse the existing scenario parser, question + scenario retrieval, VectorPrism eligible-channel scores, stored semantic graph, qualified relationships, foundation and compiler receipts. This is an independently bounded specialist pass over the same authorized sources, not an alternate global pipeline. Only current scope is supported initially. Existing foundation/graph switches are explicit prerequisites; do not silently change the original engine's configuration or modify vectors.
5. Produce a request-local `semantic_understanding` receipt with candidate relationships, source-provenance, missing roles/conditions, possible meanings, compiler diagnostics and any independently replayed proof candidate. Expose facts/assumptions/candidates distinctly. No runtime record from the benchmark annotation files may be loaded by this node. No index write, no new KB.
6. Existing reasoners/checkers remain authoritative. In shadow v0.1, even a verified candidate is not promoted, because relevance, completeness and compatibility with the original response have not been independently demonstrated for general language. An unavailable or faulty specialist returns a bounded safe error receipt; the original answer survives unchanged.
7. Existing response realization continues. Preserve every baseline answer, status, citation, clarification and proof field; only attach the new named advisory receipt when invoked. A later *separately reviewed* promotion gate may fill an unresolved answer with an independently verified result, never overwrite a supported answer or conceal conflict.

## 3. Ownership and relation datasets

- VectorPrism: same six-channel tensor contract; only eligible vectors participate. Uses existing scoped retrieval and endpoint alignments. Similarity is candidate evidence, not identity or entailment.
- PrismCortex: data storage and retrieval only. Existing immutable public semantic foundation and tenant-local source sidecars remain separate. Existing term relation table contains word co-occurrences/math relationships and remains available through its native consumers; co-occurrence cannot admit facts.
- Semantic Understanding Node: interpret candidate senses, event participants, modality, conditions, references and source scope; pass typed, provenance-backed structures into existing verification. Reuse `scenario_context`, `semantic_query_graph`, `qualified_relations`, `logical_binding` and `condition_binding`. No model training or new proof engine.
- Existing 18 nodes: continue to receive their existing required typed inputs. Deductive/compositional/nonmonotonic, temporal, causal, modal and other methods are selected only when applicable. Advisory claims never become facts.

## 4. API and activation

Operator flag `CPU_LLM_SEMANTIC_NODE=1` (default off) activates the post-engine node. For the full existing pilot use `CPU_LLM_FOUNDATION_MODE=both`, `CPU_LLM_SEMANTIC_QUERY_GRAPH=1`, `CPU_LLM_CONDITION_BINDING=1`, and `CPU_LLM_LOGICAL_COMPILER=1`; use the already configured parser and fresh/re-ingested sidecar receipts. The old `CPU_LLM_SCENARIO_EVIDENCE` flag does not own the original request in node mode. If requisite foundation or query graph is unavailable, emit `not_configured` only for an otherwise eligible request. Do not mutate environment variables to route a particular request. A paired test holds all preexisting flags and data constant except the node flag, with early experimental interception off in both arms. Existing legacy experimental tests run with node flag off.

Eligibility: unresolved ordinary single scenario (`partial`, `insufficient_evidence`, or `unsupported`); no baseline answer evidence, verified proof, clarification, explicit budget refusal, history or recovery override, strict, payment/specialist, session, or compound result. The ordinary dispatcher already authorizes access; recheck raw guard and caller scope before any additional search. Current source snapshots only. Missing or conflicting source IDs/versions, unauthorized or malformed receipts, or missing citations never qualify as a verified candidate. Receipt includes `index_write=false`, `promotion=blocked`, `baseline_status` and candidate trace. Candidate decision and checker status are labeled evaluation-only; do not copy into top-level `answer`, `answer_status`, `condition_binding` or `answer_evidence`.

## 5. Incremental implementation

- v0.1: post-engine adapter around existing semantic pilot. Preserve baseline. Unit-test default, eligibility, scope, errors, proof candidate separation, early interceptor suppression and original results. Native paired replay uses controlled cases and original 24. Report identical answer/evidence contract vs candidate coverage and proof separately. No claim that semantic parsing is solved.
- v0.2: preserve original source section ancestry, list scope and stable span links during ingestion, without duplicating text or changing raw tensors. Test source/heading scope and stale-hash/ACL boundaries. Enhance the shared semantic representation with data-driven multiple possible senses (permission vs capability, classification vs state), typed roles and explicit conditions. The original seed remains the base; version new reviewed schema packs and evaluate independent cases. Do not make a lookup a truth assertion.
- v0.3: validate reference mappings and condition/scope semantics, then project validated structures into existing logical inputs. Measure graph-only vs foundation-enriched admission, retrieval held fixed, with held-out domains and negative contrasts. Use proof-obligation retrieval only after safe bounded scope semantics are defined.
- v0.4: separately approve promotion only after independent checker, source applicability/completeness, conflicts, safety and end-to-end accuracy gates pass. Default path still works unchanged when disabled; retain fast rollback.

## 6. Acceptance criteria

1. Disabled node: original output, routing, retrieval, index and proof behavior unchanged.
2. Enabled node: original request completes first; protected/complete/guarded requests invoke no semantic provider. Compare answer, evidence, status and existing proof fields in paired native runs. No new wrong promoted conclusions by construction in shadow mode.
3. Allowed unresolved scenarios: candidate receipt contains source IDs and exact evidence, foundation release and trace, not benchmark-specific rules or user assertions as facts. All source references scoped; errors do not modify baseline. No index write.
4. Controlled underlying compiler and existing ground reasoning regressions still pass; old reviewed policy route unaffected. Frozen 24 is not a target for overfitting. Record candidate proofs and full original answer accuracy separately; a shadow node is not a fix for 0/24 automatic benchmark accuracy.
5. Do not merge or activate automatic promotion until follow-up design and independently measured improvements justify it.

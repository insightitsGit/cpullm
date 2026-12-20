# SUN deep call trace v0.1

## Motivation
The previous native CI (50541667706) stopped at the directional proof control, before the 24-case replay: the pinned dependency parser attached route qualifiers to the direct object. Neither dropping those qualifiers nor pretending they are verb-attached is safe. Continue to require structural coverage; a verified direction control must prove the correct route and never the reversed route, otherwise the observed specific object-dependent rejection is an explicitly reported abstention. The controlled role-tree unit test still requires directional identity.

## Trace contract
`CPU_LLM_SUN_DEEP_TRACE=1` enables the request-local trace inside the existing semantic scenario execution (requires `CPU_LLM_SEMANTIC_NODE=1`). Default off; no extra retrieval, node evaluation, ingestion writes, or answer changes requested. `CPU_LLM_SUN_TRACE_WORDS=1` additionally exposes individual words/tokens, intended only for the public research corpus in native CI. Default trace uses digests. Both switches are intentionally enabled for this public benchmark. No external logs or sinks are added. Never enable raw word logging for confidential workloads.

| Stage | Actual observations |
|---|---|
| Encoding / base search | query variant, rank, allowed document digest and content digest, available final score, each token span and lexical-overlap ranks |
| Word taxonomy | missing tag, skipped word, coactivation vs stored taxonomy fallback, recall budget |
| PrismResonance word call | actual modern / legacy tag lookup, authorized partner digests and observed counts |
| Resonance, ledger hydration, graph / section hydration, hop retrieval | per-call query digest, token overlap, returned source ranks and candidate status |
| Dependency parsing | token index, POS, dependency and attachment head; exact input digest |
| Reasoning registry | paired decide/embed call/result IDs, bounded input shape/digests, output detail digest structure, numeric result, duration or exception class |
| Binding, compiler, hop proof, dynamic chain | status, reason, skipped proof, count, goal blockers |
| Final gate | answer status and whether binding proof verified; no promotion |

A lexical overlap rank is **not** per-token mathematical vector attribution. The actual original word-tag lookup supplies attribution for the discrete resonance lane. The dense core remains a whole-query retrieval; measuring each token's independent vector influence would require additional counterfactual searches and is not included. Graph helper internals and routes outside the SUN request scope are not comprehensively instrumented in v0.1. The existing stage trace remains alongside the detailed trace.

Trace budgets: 1024 events, at most 640 word events and 128 dependency parse events, 128 words and 40 authorized rows per retrieval event. Truncation is reported by stage. Source identifiers are digests (including for dropped candidates); rows outside the caller scope are not exported. Inputs/results of conceptual nodes use bounded summaries, never complete vectors or arbitrary raw strings. Timings are observational and tracing overhead can affect research wall-clock limits; disable for performance measurements. No data from traces is read by proof verification. Context is reset in finally, including on failure. The original protected answer contract remains independently compared.

## Native CI
Produce `build/semantic-understanding-node/deep-traces.jsonl` with one ordered trace per benchmark case and stage-count summaries in job output, beside existing receipts. Assert base search and final-gate events. Regression tests verify scope filtering, repeated query words, hashed default, bounded call IDs, unchanged single execution, flag-off path, and context reset on errors. Existing proof controls and baseline preservation still apply. The trace is an observation layer, not a new reasoning engine.

## Native CI correction (run 50593408436)
Ingestion succeeded (1,964 matching vectors, 11,130 coactivations, 2,173 sentence tags); regression passed 153 tests and 647 subtests. The native provider and both controlled replays failed before the 24-question benchmark with `UnboundLocalError` in `scenario_context.execute_scenario`: imported `event()` was shadowed by the existing `for event in diagnostics.events` loop. Use an explicit `trace_event` import alias at the scenario and hop call sites. Added a route regression covering enhanced encoding, authorized retrieval, fusion, final receipt, and trace cleanup for legacy, SUN trace-off and SUN trace-on execution; assert answer contract, retrieval call count, and source-scope preservation. Local focused suite: 45 passing tests. Native rerun required; no semantic admission or proof gate modified.

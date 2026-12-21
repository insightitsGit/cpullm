# Combined original-engine + SUN reasoning and retrieval experiment (v0.2)

Extends SUN_ORIGINAL_ENGINE_OVERLAY_CONTRACT_V0.1.md. The original reviewed
18/24 replay remains blocked on missing original reviewed inputs. This
increment is a current-corpus scenario-path experiment, not the reviewed
policy acceptance gate or a production feature.

## Runtime and evidence flow

- Original native scenario retrieval and reasoning run first, with SUN's
  existing node flag disabled, legacy scenario flag enabled. No request
  environment changes, no new engine. The host captures a bounded scoped
  current-source snapshot before asking the original engine.
- Explicit research flag CPU_LLM_SUN_ORIGINAL_OVERLAY and trusted driver
  activate the adapter only after the original result. Existing eligibility
  gates reject verified, ambiguous, compound, strict or historical requests.
  Match original question/scenario, tenant, caller, request ID, scope, source
  bytes and foundation release; preserve baseline order and original response.
- SUN starts from the exact original engine passages, not a fresh base
  VectorPrism search. Existing read-only PrismResonance, graph/section
  hydration, semantic blueprint, dictionary, Group A/B contract and dynamic
  node chain extend its evidence. Original rows cannot be dropped; 40-row
  total budget and existing hop search limits apply.
- retrieve_semantic_target is an independent shared primitive factored from
  existing semantic_hops: typed candidate-only obligation or relation target
  -> existing scoped dense/blueprint/lexicon lookup -> PrismResonance ->
  graph hydration. Existing hop orchestration owns shared budgets and drives
  repeated original compiler/node calls. The primitive is not exposed to
  untrusted prompts or wired automatically into every one of the 18 nodes.
- Existing proof compiler and candidate receipt check exact source spans.
  Hop proof is separately replayed on the final source union; only an
  independently verified matching decision counts as a shadow candidate.
  Recheck scoped exact source bytes before and after the experiment.
- No production route or answer mutation, no persistence, no promotion.
  Current-corpus snapshot equality is not a transactional isolation guarantee
  under concurrent writers; the isolated CI appliance is the supported host.
  Partial verified claims remain protected; reviewed predicate/claim-specific
  adapter and immutable historical snapshot are pending original inputs.

## Evaluation

Run original scenario baseline and original+SUN on independently reingested
identical 17-document/187-chunk layout. New mode original_sun_overlay emits
per-case baseline labels, candidate verification and separate correctness,
source recall, source hashes, trace, latency and parity; compare unchanged
original contract for all 24 against legacy_scenario. Gold labels are never
used in the runtime adapter. No new verified answer claimed until CI returns.
The archived 18/24 reviewed baseline stays a separate audit reference.

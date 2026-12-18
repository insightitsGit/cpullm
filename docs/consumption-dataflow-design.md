# Consumption data-flow design — driving all nodes + tools for novel, verifiable answers

Scope: the **consumption layer** (how we orchestrate the engine), not engine internals. Goal:
get the best *novel yet honest* responses to an open problem (ECDSA now; any problem in general),
ending in a deterministic verification wherever one exists. Reuses existing routes only — no new
orchestration framework (Design-01 `compound/executor`, `hypothesize_one`, the specialist `ask`
routes and the 18-node panel already exist; we compose them).

## What the engine already gives us (inventory)

| layer | available now |
|---|---|
| retrieve | `index.search_allowed` (dense), `recursive_retrieval`, `eligible_retrieval.rank_eligible`, foundation typed neighborhood |
| generate | `conceptual_frontier` (analogy→abduction→argumentation), `frontier(screen=True)` (novelty-reviewed), `condition_binding`/`qualified_relations`/`scenario_context` (qualified, scenario-bound relations) |
| evaluate | 18-node panel via `reason_about` (optional condition-binding path under `CPU_LLM_CONDITION_BINDING=1`), math/derive checker |
| compose | `hypothesize_one`, Design-01 `compound/executor` (bounded DAG), `deepen` (test plans + `lead_status`) |
| verify | HNP harness (`hnp_lattice`/`hnp_bootstrap`/`hnp_floor`/`dfa`), `verify_math` — all end in `d·G==Q` |

## Where the current flow leaks (measured on the ECDSA run, see TRIAGE.md)

1. **Novelty is generated but discarded at ranking.** `hypothesize._score` never uses `novelty`;
   with `cites=0` the grounding term is 0 for all, so the ranking collapses to generic consensus.
2. **Retrieval is dense-only.** Generators see nearest-neighbour rows, so candidate pairs are
   co-occurring (obvious). The foundation's typed multi-hop edges are not used as candidate seeds.
3. **No verification loopback.** `testable` leads are reported, never actually run through the
   HNP/math harness and fed back into the ranking.
4. **Nodes abstain.** The panel mostly returns `not_applicable` because the generators don't hand
   it the qualified/scenario-bound premises the merged engine can now produce.

## The best data flow (6 stages, composing existing routes)

```
 open problem
     │
 [0] FRAME     target concept + endpoints (conceptual_target / interpret /
     │         foundation concept_candidates) + typed neighborhood as structural seeds
     ▼
 [1] RETRIEVE  breadth WITH structure = dense (search_allowed)
     │           ∪ typed multi-hop (foundation edges, ≥2 hops)
     │           ∪ recursive_retrieval  →  rank_eligible          → candidate row set
     ▼
 [2] GENERATE  run ALL generators on that set and MERGE by (subject,relation,object):
     │           conceptual_frontier + frontier(screen) + condition_binding/qualified
     │           record routes (cross-generator corroboration) + premises + novelty
     ▼
 [3] EVALUATE  18-node panel per candidate WITH condition binding on
     │           (CPU_LLM_CONDITION_BINDING=1) so qualified premises feed the nodes;
     │           math/derive check on any quantitative sub-claim
     ▼
 [4] SCREEN    novelty-aware rank (THE fix): grounding + corroboration + testable +
     │           consensus + coverage + math + **novelty** + **mechanism-specificity**
     │           − disputed; drop generic recombinations below a floor
     ▼
 [5] VERIFY    route each `testable` lead to a concrete verifier and LOOP BACK:
     │           number-theoretic → math/derive + HNP harness (d·G==Q)
     │           other            → deepen(test_plan) falsification design
     │           verified → "verified candidate"; failed → demote
     ▼
 [6] REPORT    ranked; each lead carries routes, citations, novelty, panel consensus,
               lead_status, verification outcome. UNVERIFIED unless a deterministic check passed.
```

### Why this yields *novel* yet honest answers
- **Breadth** (stage 1–2, many generators + structural seeds) widens the candidate space beyond
  co-occurrence — the only place conceptual novelty can come from without new math.
- **Filter** (stage 4) finally rewards less-trodden + specific + testable instead of generic.
- **Verify** (stage 5) is what separates this from an LLM firehose: a lead is only ever called
  "real" after a deterministic check, and everything else stays UNVERIFIED / promotion-blocked.

### Honest ceiling (unchanged)
This orchestration improves *grounding, non-obviousness and testability* of leads. It cannot
invent new mathematics; novelty stays bounded by the KB + the analogy/condition space. The win is
the quality and defensibility of leads, and that the good ones get verified.

## Domain binding
- **ECDSA:** stage-5 verifier = the HNP harness (`tools/research/ecdsa/*`), target `d·G==Q`.
- **Any other problem:** stage-5 verifier = math/derive if quantitative, else `deepen(test_plan)`
  as the falsification design; the rest of the flow is domain-agnostic.

## Implementation
Consumption layer only (`tools/research/orchestrate_discovery.py`): consume `app.hypothesize`,
`app.ask(frontier=…)`, `app.reason_about(context=True)` with condition binding, apply the
novelty-aware re-rank and the verification routing in the driver. No engine files edited, so it
composes cleanly with the engine-enhancement work happening in parallel.

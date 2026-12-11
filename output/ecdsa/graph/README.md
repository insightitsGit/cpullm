# Graph-growth inference over the ECDSA/ECDLP KB

`tools/research/graph_reason.py` turns the KB into a graph — **every fact is a node, every retrieved
relation is an edge** — then grows it by bounded inference: it derives new relations, reifies each as a
new **inference node** carrying its provenance, and feeds those back so later rounds build on them. It is
an iterative closure that stops at a fixpoint or a budget, logs every round, and promotes nothing.

## Rules (each derived edge is grounded in real edges, never a speculative leap)

| rule | pattern | new relation |
|---|---|---|
| **R1 leads_to** | forward chain `A → … → C` | `(A, leads_to, C)` with the full chain + citations |
| **R2 co_route** | two distinct routes converge on `X` | `(A, co_route_to[X], B)` — alternative routes |
| **R3 depends_on** | a route meets a `requires` edge | `(A, depends_on, R)` |

## This run (KB = ecdsamath, 124 facts)

```
SEED : 60 fact nodes, 58 base edges
GROWN: 171 nodes (111 inference nodes), 109 reachable pairs, 4 rounds, stopped = fixpoint
round 1: +94  (leads_to 34, co_route 60)
round 2: +15  (leads_to 15)         <- 3-hop mechanisms reach private key recovery
round 3:  +2  (leads_to 2)          <- 4-hop mechanisms
round 4:  +0                        <- fixpoint
```

**26 derived multi-hop mechanisms terminate at `private key recovery`** — the whole attack surface,
materialised as first-class nodes, e.g.:

- `smooth group order → Pohlig-Hellman → subgroup discrete logarithms → discrete logarithm → recovery` (4 hops)
- `magic state distillation → quantum error correction → fault-tolerant QC → Shor → recovery` (4 hops)
- `side-channel → nonce leakage → hidden number problem → recovery` (3 hops)
- `identical r → two equations → solvable linear system → recovery` (3 hops, the reuse mechanism)

Every derived node keeps a citation-backed provenance trail, e.g.:

```
INFERRED: Side channel attacks -leads_to-> private key recovery   (round 2)
   via: Side channel attacks -increases-> nonce leakage           [ref:Benger2014-flush-reload#01]
   via: nonce leakage        -causes->    hidden number problem   [ref:Benger2014-flush-reload#04]
   via: hidden number problem -increases-> private key recovery   [ref:BonehVenkatesan1996-hnp#02]
```

## Notes, honest

- **`depends_on` = 0 here**: this KB's relation extractor emits causal/structural kinds
  (`causes, increases, is_a, has, supports`) but no `requires` edges, so R3 has nothing to fire on. The
  rule stays in the engine for KBs that do carry `requires`.
- **`co_route` is O(n²)**, so it is hard-capped (`max_co_route=60`, only targets with ≥3 routes) to keep
  it from starving the useful rules.
- **Bounded**: `max_rounds`, `max_inferences`; growth also stops at the fixpoint it reached here.
- **No promotion**: every inference node is `UNVERIFIED_HYPOTHESIS`, `index_write=False`; provenance (with
  citations) survives every stage.

## What this is, and is not

It **explicates what the KB already implies** — multi-hop mechanisms and convergences become explicit,
queryable nodes with provenance. It does **not** invent new cryptography and does **not** get closer to
solving the ECDLP; a longer reachable path is still only as strong as the facts it chains, and every one of
these remains a known, conditional result.

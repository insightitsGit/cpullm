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

## Multi-modal edge endorsement — each edge is backed by reasoning KINDS that support each other

`graph_reason.endorse(adj, label, inferences, counter_adj)` (KB-agnostic) tags **every** edge, base or
derived, with the reasoning modes that independently back it. An edge endorsed by several modes is mutually
corroborated; the argumentation mode withholds support where a known defense undermines the chain.

Each mode is a structural/evidential proxy (no reliance on the non-discriminative panel):

| mode | an edge earns it when… |
|---|---|
| deductive | it is a sound forward chain (by construction) |
| causal | every step is a cause/effect kind (`causes` / `increases`) |
| evidential | every step carries a citation |
| inductive | the target is reached by ≥3 distinct subjects (the pattern generalises) |
| analogical | the subject has a structural twin (shares ≥2 successors with another node) |
| abductive | the subject is a root — a primary explanation for the target |
| argumentation | no node on the chain is undermined by a preventive edge (survives counter-evidence) |

This run:

```
mode histogram : deductive 169, causal 163, evidential 169, inductive 100,
                 abductive 88, argumentation 20, analogical 12
edges >=3 modes : 169 / 169   (max strength 7)
```

Strongest, most-corroborated edges (strength 7 — all modes agree), e.g.
`side-channel → nonce leakage`, `cache-timing → nonce leakage`, `LadderLeak → nonce leakage`.

**50 edges are contested** — argumentation is withheld because the chain touches a node a defense
undermines (e.g. `nonce leakage → hidden number problem`, `hidden number problem → private key recovery`
are reachable, but the preventive side of the KB — deterministic nonces, constant-time, etc. — undermines
those nodes). So the attack support and the defense counter-reasoning coexist on the same graph and the
endorsement makes the tension explicit, per edge.

Because `endorse` takes any `adj/label/inferences`, this works on **any KB**, not just ECDSA.

## Graph + the fallback ladder (graph_rotation.py)

The bounded rotation controller is wired onto the grown graph: its `path_check` runs over the **grown
closure** (base edges + derived `leads_to`), and the ladder is

```
18-node panel  ->  path_check(grown graph)  ->  derive  ->  math  ->  LLM reframe (re-verified)
         (rotate on each wall; LLM is the fallback-of-the-fallback, bounded, never the authority)
```

Run over the grown graph, `settled_by = {path_check: 6, llm→path_check: 1}`:

- 5 grounded mechanisms (`side-channel → recovery`, `Shor build-up → recovery`, …) — the panel walls on
  conflict, **path_check settles them supported** from the grown closure.
- the false claim `deterministic nonces → private key recovery` — **path_check settles it against** (not
  reachable).
- an under-specified question (`What most improves ECDSA nonce safety?`) — panel + math + derive all wall,
  so the **LLM reframes** it into the graph claim `deterministic nonces → ECDSA security`, which
  **path_check then verifies** → settled by `llm→path_check`, flagged LLM-assisted. The LLM never decides;
  the graph does.

So the graph is the substrate and the fallback ladder is how any claim is resolved against it, with the LLM
only as the last, re-verified resort. Receipt: `graph-rotation.json`.

## What this is, and is not

It **explicates what the KB already implies** — multi-hop mechanisms and convergences become explicit,
queryable nodes with provenance. It does **not** invent new cryptography and does **not** get closer to
solving the ECDLP; a longer reachable path is still only as strong as the facts it chains, and every one of
these remains a known, conditional result.

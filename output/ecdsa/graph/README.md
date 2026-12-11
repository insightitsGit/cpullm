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

## Grounding the 18-node panel with opposing evidence (grounded_panel.py)

The raw panel (`app.reason_about(subject, relation, object, premises=[one affirming premise])`) returns a
**near-constant** reading for every relational claim — `consensus ≈ 0.881, conflict=True` whether the claim is
true or false. It is judging the *form* "X enables Y", and its built-in `opposing()` only matches a direct
same-endpoint opposite-sign edge, which multi-hop ECDSA claims never have. So the 18 nodes never
discriminate, and the earlier ladder had to let `path_check` do all the deciding.

`tools/research/grounded_panel.py` fixes that **without touching the engine**. For a claim `subject → object`
it supplies the panel real evidence from the KB graph:

- **supporting:** it reconstructs the actual forward chain `subject → … → object` (BFS over the KB edges) and
  feeds it as a multi-link candidate with a per-hop, citation-backed premise, so the support family
  (fuzzy/compositional/probabilistic/evidential/causal/deductive/…) sees true coverage;
- **opposing:** it pulls the preventive edges out of the subject (`undermines/decreases/constrains`) and any
  edge where the subject *supports a defense* of the goal, and passes that list straight into
  `reasoning_panel(..., opposing=…)`, so the **argumentation** node (H defeated by any attacker) and the
  **nonmonotonic** node (`defeated = bool(opposing)`) actually react.

The verdict is then polarity-aware: a grounded chain with no opposition and a high support mean →
`supported`; no mechanism path, or opposing edges present → `against`.

Run over the ecdsamath KB (`ground_panel.py`, receipt `grounded-panel.json`):

```
claim                                           ungrounded        grounded   argumentation  opposing  path
nonce reuse            → private key recovery    0.881 conflict    SUPPORTED      1.0           0       3-hop
hidden number problem  → private key recovery    0.881 conflict    SUPPORTED      1.0           0       1-hop
Side channel attacks   → private key recovery    0.881 conflict    SUPPORTED      1.0           0       3-hop
deterministic nonces   → private key recovery    0.881 conflict    AGAINST        0.0           2       none
a fresh random nonce   → private key recovery    0.881 conflict    AGAINST        1.0           0       none
```

**5/5 discriminated.** The ungrounded column is flat; grounded, the **argumentation node flips 1.0 ↔ 0.0**
and the verdict separates the three real attack chains from the two false claims. Note the two *against*
rows are rejected for different, honest reasons: `deterministic nonces` is actively defeated (two preventive
edges, e.g. `deterministic nonces → decreases → nonce reuse`, argumentation 0.0), while `a fresh random
nonce` has no opposing term in the KB and is rejected purely by **absence of any mechanism path** — the panel
does not pretend to a counter-argument it was not given.

This means the panel can now *contribute* a verdict to the fallback ladder instead of always walling on
conflict. It is still advisory: `index_write=False`, every verdict an `UNVERIFIED_HYPOTHESIS`, and it does
not get closer to breaking the ECDLP.

## Dynamic logical combination — the 18 nodes, gated so they stop conflicting (dynamic_logic.py)

`cpu_llm.reasoning.aggregate` averages every applied node and raises `conflict` whenever a high and a low
reading coexist. For a relational claim that is unavoidable: the "form" nodes read high on the shape
`X enables Y` while the mechanism nodes read low when no chain exists, so the panel reports perpetual
conflict and decides nothing. But those nodes are not peers answering one question — some establish whether
a grounded chain exists, some test whether it is defeated, the rest only corroborate a chain already
established. `tools/research/dynamic_logic.py` runs them in that dependency order and combines them with
logic, not arithmetic:

```
GATE   (deductive, evidential, abductive)      is there a real, cited chain?          AND / min
DEFEAT (argumentation, nonmonotonic)           is it defeated by opposing evidence?   veto
SUPPORT(causal, compositional, inductive, …)   how well is the chain corroborated?    weighted mean,
                                                                                       only once the gate passes
CONTEXT(modal, temporal, spatial, …)           qualifiers, reported, never decisive
```

Disagreement across stages is resolved by **precedence** (a failed gate or a veto wins), so the output is a
single coherent verdict with **`conflict=False` by construction** and a printed `order` (e.g.
`GATE>DEFEAT>SUPPORT>CONTEXT`, or `GATE>DEFEAT>CONTEXT` when a veto short-circuits). It invents nothing — it
only orders and gates the readings the nodes returned.

## Close-guess hypothesis engine — guess, then test and verify (guess_engine.py)

`tools/research/ecdsa/guess_engine.py` makes **close** guesses (never unrelated ones) and routes each to a
verifier:

1. **Close by construction** — candidates are generated by reverse-BFS from the goal over the KB graph
   (radius 4), so every guess is graph-connected to `private key recovery` and ranked by hop distance.
2. **Scored by the gated logic** — each candidate's 18-node readings (via `grounded_panel`) go through
   `combine_dynamic`; no conflict flag, one verdict.
3. **Tested by the two math nodes** — a guess whose chain runs through the reuse mechanism is tested on a
   real secp256k1 instance: recover the nonce `k=(h1−h2)/(s1−s2)`, the key `d=(s1·k−h1)/r`, and verify by
   exact scalar multiplication (`d·G == Q`) **and** independently by the math node (the signing-identity
   residues `s·k − (h + r·d)` must cancel to 0 mod n). Identity-shaped guesses go to the derive node. A
   guess is marked `VERIFIED` only when a deterministic check passes.

Run over the ecdsamath KB (receipt `guess-engine.json`):

```
36 close guesses | 29 supported by the gated logic | 17 VERIFIED by a deterministic recovery
  reuse  (5): solvable linear system · nonce reuse · Two equations · Weak RNG · identical r
  HNP   (12): hidden number problem · nonce leakage · biased nonces · bounded nonce · partial nonce
              leakage · short lattice vector · side-channel attacks · cache-timing leakage · hardware
              fault · LadderLeak · known nonce bits · Minerva
```

The 17 verified guesses are **the two real recovery mechanisms**, each as the KB surfaces it under several
node labels. Both recover the private key *exactly* on synthetic secp256k1 instances (every one checked by
`d·G == Q`):

- **nonce reuse** — recovered in closed form and cross-checked by the math node (residues cancel to 0).
- **the HNP / biased-nonce chain** — recovered by a real **lattice attack** (see below), which is what turned
  the side-channel / partial-leak / Minerva / LadderLeak labels from `plan` stubs into `VERIFIED`.

Both are **conditional on a nonce defect** (reuse, or a bias/leak). The defended claims (`secret nonce`,
`Lattice reduction` on its own, `Shor`, `Pollard rho`, `smooth group order`) are vetoed by the DEFEAT stage.

### The HNP lattice attack, actually run (hnp_lattice.py)

`tools/research/ecdsa/hnp_lattice.py` is a self-contained Boneh–Venkatesan / Nguyen–Shparlinski attack with
its own exact-integer secp256k1 arithmetic and an exact-rational LLL (no external lattice library). For
signatures with nonce `k_i`, `k_i = (u_i + t_i·d) mod n` with `t_i=s_i⁻¹r_i`, `u_i=s_i⁻¹h_i`; when the
nonces are biased small the nonce vector is an unusually short vector of a lattice, LLL finds it, and `d`
falls out of one signing equation. Verified against `d·G == Q` on synthetic instances:

```
m=3  nonce<2^100  (leak 156 MSBs): verified=True  exact=True
m=4  nonce<2^110  (leak 146 MSBs): verified=True  exact=True   <- the instance the guess engine runs
m=5  nonce<2^120  (leak 136 MSBs): verified=True  exact=True
```

(Receipt `hnp-lattice.json`.) The pure-Python exact LLL is the bottleneck, so this demo leaks generously and
uses few signatures to keep the lattice small; the few-bit regime below trades that for many more signatures
leaking far fewer bits — the mechanism is identical. It recovers a key only from biased/leaked nonces and
**does not break the ECDLP**.

### Few-leaked-bit HNP, the real-world regime (hnp_fewbits.py)

`hnp_lattice.reduce_lattice` uses **fpylll** (LLL + BKZ) when it is installed, falling back to the exact
LLL otherwise. With BKZ the attack scales toward the realistic case — a handful of leaked bits per nonce over
many signatures, the Minerva / LadderLeak class. On synthetic secp256k1 (`hnp-fewbits.json`):

```
m=50  leak=8 MSB/nonce   BKZ(block=10): verified=True exact=True  (~31s)
```

i.e. recovering the key from only the top 8 bits of each nonce (248 bits unknown) over 50 signatures — far
past the reach of the pure-Python LLL. Same verification (`d·G == Q`); only the reducer changed. Pushing to
fewer bits (4–1) needs more signatures and a larger BKZ block; the driver (`hnp_fewbits.py`) runs those
cases with per-case time caps so the sweep stays bounded on modest hardware. `fpylll` (+`cysignals`) is an
**optional** accelerator (`pip install fpylll cysignals`); without it everything still runs on the exact LLL
at generous leak.

### Differential fault analysis (dfa.py)

The fault-injection chain, made executable. A correct signature with nonce `k` and a faulty one whose nonce
is `k + e` for a known/bounded `e` give the key from one linear equation:

```
d = (h2 − s2·s1⁻¹·h1 − s2·e) / (s2·s1⁻¹·r1 − r2)   (mod n)
```

Verified on synthetic secp256k1 (`dfa.json`): with `e` known, instant exact recovery; with only a bound on
`e`, the engine searches the range and keeps the `d` that satisfies `d·G == Q` (e.g. true `e=197` found over
~1200 trials in ~7s). Real on secp256k1 **if** the signer can be fault-injected; it is an implementation
fault, not a curve weakness, and does not break the ECDLP.

### Weak-parameter attacks on toy curves (toy_ec.py, weak_attacks.py, run_weak_attacks.py)

The remaining three catalog candidates, built and verified on **toy curves** (small primes, so they finish
instantly). These do **not** threaten secp256k1 — each exists to illustrate the mechanism and the reason it
is blocked on a real curve. Verified by `d·G == Q` on the toy curve (`weak-attacks.json`):

```
Pollard rho     : prime-order toy curve (order 977)          secret 701  -> recovered 701   verified
Pohlig-Hellman  : smooth order, ord(G)=520 = 2^3·5·13         secret 222  -> recovered 222   verified
Invalid-curve   : static-ECDH oracle, no point validation     secret 513  -> recovered 513   verified (via small-order primes 5,7,29)
```

- **Pollard's rho** — generic sqrt-time DLP (Floyd cycle detection). Blocked on secp256k1: ~2¹²⁸ work.
- **Pohlig–Hellman** — per-subgroup DLP (BSGS) + CRT over the smooth factorisation. Inapplicable to
  secp256k1: its order is prime, so there are no small subgroups.
- **Invalid-curve** — a static-ECDH oracle that skips on-curve validation leaks `d mod small primes` via
  small-order points on curves sharing the addition law; CRT recovers `d`. Blocked by validating that input
  points lie on the real curve.

Honest limits: `supported`/`against` here are **KB-structural** verdicts (a grounded, undefeated chain vs a
chain whose entry node carries opposing/defensive edges) — not feasibility judgements, and because DEFEAT
keys off edges on the entry node, the same mechanism can read differently depending on which node you enter
from. Nothing is promoted (`index_write=False`); every guess stays an `UNVERIFIED_HYPOTHESIS` until a
deterministic test flips it to `VERIFIED`. **None of this gets closer to breaking the ECDLP** — the one
verified recovery needs the nonce to leak.

## What this is, and is not

It **explicates what the KB already implies** — multi-hop mechanisms and convergences become explicit,
queryable nodes with provenance. It does **not** invent new cryptography and does **not** get closer to
solving the ECDLP; a longer reachable path is still only as strong as the facts it chains, and every one of
these remains a known, conditional result.

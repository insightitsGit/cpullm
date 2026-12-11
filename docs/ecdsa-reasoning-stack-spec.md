# Spec — ECDSA/ECDLP reasoning & recovery stack

Status: implemented, advisory. Branch: `claude/cpullm-master-implementation-xlk0se`.
Scope: the research tooling under `tools/research/` (and its `ecdsa/` drivers) that turns the ECDSA
knowledge base into a graph, reasons over it with the 18 conceptual nodes and the two math nodes, and
proposes + tests private-key-recovery hypotheses.

This document specifies **what was built, how each piece works, what it guarantees, and where the gaps
are**. It is a spec for a reasoning/verification pipeline, not a cryptanalysis result.

---

## 1. Purpose

Given a knowledge base of ECDSA/ECDLP facts, the stack should:

1. make the KB's implied multi-hop attack mechanisms **explicit and queryable**;
2. judge a relational claim (`X → private key recovery`) with the 18 reasoning nodes **without the
   perpetual "conflict" that made them non-discriminative**;
3. produce **close** hypotheses (graph-connected to the goal, never unrelated);
4. **test and verify** the hypotheses that have an executable check, using the two math nodes / exact
   arithmetic / a lattice solver, and confirm every recovery against the public key (`d·G == Q`);
5. keep the whole thing **bounded, logged, and honest**.

## 2. Non-goals and hard constraints

- **Does not break the ECDLP.** The only recoveries that produce a key are *conditional on a nonce defect*
  (reuse, bias, or leak). A correct signature with a fresh uniform nonce yields nothing.
- **Advisory only.** `index_write=False` everywhere; no hypothesis is promoted into the KB. Every unproven
  item is an `UNVERIFIED_HYPOTHESIS` until a deterministic check flips it to `VERIFIED`.
- **Evidence provenance survives every stage** (citations carried from KB rows → graph edges → panel
  premises → catalog rows).
- **Deterministic controls are not overridable** by any model/LLM step; the LLM fallback is bounded and
  re-verified, never the authority.
- No competing orchestration framework; reuses the existing `Appliance`, reasoning registry, `aggregate`,
  `reason_about`, math node and derive node.

## 3. Components

| # | file | role |
|---|---|---|
| 1 | `tools/research/ecdsa/facts.json`, `facts_math.json` | curated single-fact KB (concepts + math definitions) |
| 2 | `tools/research/ecdsa/ingest.py` | ingest facts into a namespace (`consolidate=end`, unique-name guard) |
| 3 | `tools/research/ecdsa/verify_math.py` | dual math-node verifier (arithmetic probes + derive-node identities) |
| 4 | `tools/research/ecdsa/propose_methods.py` | `build_edges` / `build_counter_edges`: KB rows → forward adj + preventive (defense) adj |
| 5 | `tools/research/graph_reason.py` | bounded graph growth (`grow`) + multi-modal edge endorsement (`endorse`) |
| 6 | `tools/research/ecdsa/grow_graph.py`, `graph_rotation.py` | drivers that grow the graph and run the fallback ladder over it |
| 7 | `tools/research/rotation.py` | bounded rotation controller (math → derive → panel → path_check → LLM reframe) |
| 8 | `tools/research/grounded_panel.py` | grounds the 18-node panel with the real supporting chain **and** opposing/contesting KB evidence |
| 9 | `tools/research/dynamic_logic.py` | gated logical combination of the 18 node readings (no conflict flag) |
| 10 | `tools/research/ecdsa/hnp_lattice.py` | self-contained HNP lattice attack (exact secp256k1 + exact-rational LLL; `reduce_lattice` uses fpylll LLL+BKZ when present) |
| 11 | `tools/research/ecdsa/hnp_fewbits.py` | HNP in the realistic few-leaked-bit regime (fpylll BKZ) |
| 11a | `tools/research/ecdsa/hnp_bootstrap.py` | self-feeding loop: consume leaks until `d·G==Q`, then consume `d` for every full nonce (bounded) |
| 11b | `tools/research/ecdsa/hnp_1_2_bits.py`, `hnp_floor.py` | push to 1–2 leaked bits (honest negative) + feasibility-floor sweep |
| 12 | `tools/research/ecdsa/dfa.py` | differential fault analysis recovery (known / bounded nonce fault) |
| 12b | `tools/research/ecdsa/toy_ec.py`, `weak_attacks.py`, `run_weak_attacks.py` | toy-curve attacks: Pollard rho, Pohlig–Hellman, invalid-curve |
| 13 | `tools/research/ecdsa/guess_engine.py` | close-guess generator → scores via `grounded_verdict` → tests via HNP / reuse / DFA |
| 14 | `tools/research/ecdsa/catalog.py` | gathers every guess into a documented table + the candidate roadmap |
| 15 | `grounded_panel.grounded_verdict(...)` | research integration surface: one call = grounded panel + gated dynamic logic → one verdict |
| 16 | `cpu_llm/reasoning/dynamic.py` | **core** gated combiner; `reason_about(..., combine="dynamic")` exposes it on the public API (opt-in, backward compatible) |
| 17 | `tests/test_ecdsa_recovery.py`, `tests/test_dynamic_logic.py` | regression tests (dynamic logic, secp256k1, HNP, DFA, toy-curve attacks) — no Postgres/encoder needed |

Receipts land under `output/ecdsa/` (`graph/`, `rotation/`, `methods_math/`). `output/ecdsamath/state/` is
regenerable and git-ignored.

## 4. Data flow

```
facts*.json ──ingest──▶ KB (namespace ecdsamath, pgvector)
     │
     ├─ build_edges ─────────▶ adj  (forward mechanism edges, cited)
     └─ build_counter_edges ─▶ counter_adj  (preventive/defense edges)
                     │
        grow + endorse ──▶ explicit multi-hop inference nodes (UNVERIFIED_HYPOTHESIS, cited)
                     │
   guess_engine:  reverse-BFS(goal, radius 4) ──▶ close candidates
          for each candidate:
            grounded_panel(subject→goal, adj, counter_adj, rows)
                 ├─ reconstruct forward chain  → per-hop cited premises → 18 nodes see true support
                 ├─ entry-node opposition      → argumentation/nonmonotonic (veto)
                 └─ chain-step defense          → `contested`
            combine_dynamic(node_values, chain_present, contested)   → verdict (gated, conflict-free)
            if verdict in {supported, contested}: classify_and_test → verifier
                 ├─ reuse mechanism  → closed-form recovery + math-node residue check
                 └─ HNP mechanism    → hnp_lattice LLL recovery
            verify: d·G == Q  → VERIFIED | else keep as hypothesis/plan
                     │
          catalog ──▶ output/ecdsa/graph/close-guesses.{md,json}
```

## 5. Key specifications

### 5.1 Grounded panel (`grounded_panel.py`)

- **Input:** `(subject, relation, object, adj, counter_adj, label, rows, encode)`.
- **Supporting evidence:** reconstruct the shortest forward chain `subject → … → object` (BFS over `adj`),
  feed it to `reasoning_panel` as a multi-link `Candidate` with a per-hop, citation-backed premise so the
  support family (fuzzy/compositional/probabilistic/evidential/causal/deductive/…) reads true coverage.
- **Opposing evidence:** preventive edges out of the entry node + "entry supports a defense of the goal" →
  passed as `opposing=` so the **argumentation** (defeated by any attacker) and **nonmonotonic**
  (`defeated=bool(opposing)`) nodes actually react.
- **Contesting evidence (chain-aware):** any **intermediate** path node (the goal itself excluded) that a KB
  defense undermines → returned as `contested`.
- **Output:** per-node readings (`node_values`), `opposing`, `contested`, a panel verdict, and the path.

### 5.2 Dynamic logical combination (`dynamic_logic.py`)

Replaces the flat average in `cpu_llm.reasoning.aggregate` (which flagged `conflict` whenever high and low
readings coexisted). Runs the nodes in a **gated dependency order**:

```
GATE   (deductive, evidential, abductive)      AND / min   — is there a grounded chain?
DEFEAT (argumentation, nonmonotonic)           veto        — is the entry node defeated?
SUPPORT(causal, compositional, inductive, …)   weighted mean, counted only once the gate passes
CONTEXT(modal, temporal, spatial, …)           reported, never decisive
```

Disagreement is resolved by **precedence**, so the output carries a single verdict and **`conflict=False` by
construction**. Verdict semantics:

| verdict | meaning | tested? |
|---|---|---|
| `supported` | grounded, not defeated, no mitigated step | yes |
| `contested` | grounded + corroborated, but a KB defense undermines a step on the path (still executes when its precondition holds) | yes |
| `against` | entry node directly defeated, or no grounded chain | no |
| `inconclusive` | grounded, not defeated, weak corroboration | no |

### 5.3 HNP lattice solver (`hnp_lattice.py`)

- Self-contained: exact-integer secp256k1 (`scalar_mul`) + exact-rational **LLL** (incremental
  Gram–Schmidt, whole lattice scaled by `n` to stay integer). No external lattice library.
- Boneh–Venkatesan / Nguyen–Shparlinski: `k_i = (u_i + t_i·d) mod n`; biased-small nonces make the nonce
  vector an unusually short lattice vector; LLL finds it, `d` falls out of one signing equation.
- **Verification:** recovered `d` must satisfy `d·G == Q`.
- Validated: `m=3/4/5` signatures with top `156/146/136` nonce bits known → exact recovery.

### 5.4 Reuse recovery (`guess_engine.recover_from_reuse`)

- `k = (h1−h2)/(s1−s2) mod n`, `d = (s1·k − h1)/r mod n` on a synthetic reused-nonce instance.
- **Double check:** `d·G == Q` (curve) **and** the math node confirms the signing-identity residues
  `s·k − (h + r·d)` cancel to `0 mod n`.

### 5.5 Guess catalog (`catalog.py`)

Reads the guess-engine receipt; emits `close-guesses.md` (+ `.json`) with, per guess: entry node, hops,
type (number / algorithm / rejected), execution method, the dynamic-logic log
(`order; gate; support; opposing`), and the result (recovered `d` + precondition, or plan, or veto reason).
Also lists the five candidate attacks to build next.

## 6. Current results (KB = `ecdsamath`)

- Graph growth: 60 seed nodes / 58 edges → 171 nodes (111 inference), 4 rounds to fixpoint; 26 derived
  multi-hop mechanisms terminate at recovery.
- Panel grounding: ungrounded `reason_about` is flat (`consensus≈0.881, conflict` for every claim);
  grounded + gated, it discriminates 5/5 on the true/false test set.
- Guess engine: **36 close guesses → 17 supported + 12 contested (29 grounded) + 7 against → 17 VERIFIED**.
  The 17 verified are **two real mechanisms** under multiple KB labels: nonce reuse (5) and the HNP /
  biased-nonce chain (12, incl. side-channel, partial leakage, LadderLeak, Minerva). Both recover `d`
  exactly; both are conditional on a nonce defect.

## 7. Invariants (must hold)

1. No KB write from any research driver (`index_write=False`).
2. Every recovery claim is checked against `d·G == Q` before it is labelled `VERIFIED`.
3. Bounds: graph growth (`max_rounds`, `max_inferences`), rotation (`max_steps`, `max_llm_assists`), BFS
   radius — all finite; no unbounded recursion.
4. The LLM fallback carries no credentials, cannot write the index, and every reframe is re-verified by a
   deterministic capability.
5. Appliance-creating code stays under `if __name__ == "__main__":` (spawn-pool re-import).

## 8. Gaps & limitations

| gap | status |
|---|---|
| Panel always reported `conflict`, deciding nothing | **fixed** — grounding + gated `dynamic_logic` |
| Same mechanism read differently by entry node (Shor AGAINST, but SUPPORTED via Magic-state build-up) | **fixed** — chain-aware `contested` verdict; the build-up chain is now CONTESTED, consistent with Shor |
| HNP chain was only a `plan` stub | **fixed** — `hnp_lattice.py` runs the real LLL attack |
| Pure-Python exact LLL is slow (dim ≳ 10) → demo leaks many bits over few signatures | **fixed** — `reduce_lattice` uses fpylll LLL+BKZ when installed; `hnp_fewbits.py` recovers down to a few leaked bits/nonce over dozens of signatures |
| Fault-injection chain was not executable | **fixed** — `dfa.py` recovers the key from a correct+faulty signature pair (known or bounded nonce error) |
| New modules had no regression tests | **fixed** — `tests/test_ecdsa_recovery.py` + `tests/test_dynamic_logic.py` (21 tests, dependency-light) |
| Gated logic lived only in research drivers | **fixed** — moved to `cpu_llm.reasoning.dynamic`; public `reason_about(combine="dynamic")` returns a conflict-free verdict alongside the (unchanged) flat aggregate |
| `depends_on` graph rule never fires | **by design** — this KB's extractor emits causal/structural kinds, not `requires` |
| Verdicts are KB-structural, not feasibility judgements (Shor/Pollard "against" via opposing edges, not cost) | **documented** — feasibility is out of scope for the logic layer |
| Some KB node labels are noisy (`transform`, `reuse`) | **minor** — extraction quality; does not affect verified mechanisms |

## 9. Roadmap — candidate attacks to build next

From `close-guesses.md` §"5 candidate attacks" — **all five are now built and verified**:

- **HNP with few leaked bits** (`hnp_fewbits.py`, fpylll BKZ) — real secp256k1, Minerva/LadderLeak class.
- **Differential fault analysis** (`dfa.py`) — real secp256k1 *if* the signer can be glitched.
- **Invalid-curve / small-subgroup** (`weak_attacks.py`) — toy oracle that skips point validation.
- **Pohlig–Hellman** (`weak_attacks.py`) — smooth-order toy curve (secp256k1 has prime order).
- **Pollard's rho** (`weak_attacks.py`) — prime-order toy curve (infeasible at 256-bit).

Each verifies by `d·G == Q`. The last three run only on toy/weak parameters and are blocked on secp256k1 for
the reasons noted; they illustrate the mechanism and the defence. Next steps are now about depth (push
few-bit HNP to 1–2 bits; wire `grounded_verdict` into the core pipeline pending owner approval), not breadth.

### Optional dependency

`fpylll` (+ `cysignals`) accelerates the lattice reduction (LLL/BKZ) and is required only for the few-bit HNP
regime (`hnp_fewbits.py`). Everything else — including `hnp_lattice.py` at generous leak — runs on the
self-contained exact-rational LLL with no external dependency. `reduce_lattice` auto-detects fpylll and falls
back cleanly.

## 10. Reproduce

```bash
# (Postgres on :5433 with the ecdsamath state present)
python tools/research/ecdsa/grow_graph.py   output/ecdsamath/state ecdsamath output/ecdsa/graph
python tools/research/ecdsa/guess_engine.py                       # 36 guesses, 17 verified
python tools/research/ecdsa/hnp_lattice.py  output/ecdsa/graph/hnp-lattice.json   # generous-leak HNP
python tools/research/ecdsa/dfa.py          output/ecdsa/graph/dfa.json           # fault analysis
python tools/research/ecdsa/hnp_fewbits.py  output/ecdsa/graph/hnp-fewbits.json   # needs fpylll
python tools/research/ecdsa/run_weak_attacks.py                   # Pollard rho, Pohlig-Hellman, invalid-curve
python tools/research/ecdsa/catalog.py                            # close-guesses.md + .json

# fast regression tests (no Postgres / encoder):
python -m pytest tests/test_ecdsa_recovery.py -q
```

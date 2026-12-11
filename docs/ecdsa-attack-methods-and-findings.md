# ECDSA key-recovery — methods, design, and findings

Status: implemented, advisory, honest. Branch `claude/cpullm-master-implementation-xlk0se`.
Companion to [`ecdsa-reasoning-stack-spec.md`](ecdsa-reasoning-stack-spec.md) (the reasoning pipeline).
This document is the **attack catalogue**: every key-recovery method we built, the design that proposes and
grades them, and what actually happened when we ran them — including what did **not** work.

## 0. The one honest sentence

**Nothing here breaks the ECDLP.** Every method that recovers a key on real secp256k1 is *conditional on a
defect* in how a signature was produced (a reused, biased, leaked, or fault-injected nonce) or on *weak
curve parameters* (small or smooth order, or an unvalidated input point). A correctly produced signature,
with a fresh uniform nonce on a prime-order 256-bit curve, yields nothing. Success is never asserted from a
norm or a heuristic — it is asserted only when the recovered scalar `d` satisfies `d·G == Q` against the
public key (and, for nonces, `(k·G).x ≡ r`).

---

## 1. Methods

Each method is self-contained, exact-integer, and ends in a curve check. File paths are under
`tools/research/ecdsa/`.

### 1.1 Nonce reuse — `guess_engine.py` verifier
If one key signs two messages `(r, s₁, h₁)`, `(r, s₂, h₂)` with the **same** nonce `k` (same `r`), then
`k = (h₁ − h₂)·(s₁ − s₂)⁻¹ mod n` and `d = (s₁·k − h₁)·r⁻¹ mod n`. One linear solve, verified by `d·G == Q`.
- **Precondition:** nonce repeated across two signatures.
- **Mitigation:** unique per-message nonce; RFC 6979 deterministic nonces.
- **On secp256k1:** not blocked — a signer defect (this is the PS3 / many-wallet break).

### 1.2 HNP / biased nonce (Boneh–Venkatesan, Nguyen–Shparlinski) — `hnp_lattice.py`
For signatures with nonce `kᵢ`,
`kᵢ = (uᵢ + tᵢ·d) mod n`, with `tᵢ = sᵢ⁻¹rᵢ`, `uᵢ = sᵢ⁻¹hᵢ`.
If the nonces are **biased small** (top `ℓ` bits known zero, i.e. `kᵢ < 2^{256−ℓ}`), the vector of nonces
is an unusually short vector of a lattice. We build the balanced Boneh–Venkatesan lattice — square
`(m+2)×(m+2)`, scaled by `n` to stay integer so the bound coordinate is `B = 2^{256−ℓ}`:

```
M[i][i]   = n·n                      (i < m)
M[m][i]   = n·tᵢ ,  M[m][m]   = B
M[m+1][i] = n·uᵢ ,  M[m+1][m+1] = n·B
```

Lattice reduction (LLL, then BKZ) surfaces the short vector; its first `m` coordinates are `n·kᵢ`, so we
read a nonce off any reduced row, solve the signing equation for `d`, and verify `d·G == Q`.
- **Reducer:** `reduce_lattice()` uses **fpylll** LLL (+BKZ at a given block size) when available, and falls
  back to a self-contained **exact-rational LLL** (`fractions.Fraction`, incremental Gram–Schmidt) otherwise.
- **Precondition:** a few nonce bits biased/leaked over many signatures (Minerva, LadderLeak, TPM-FAIL).
- **Mitigation:** unbiased RNG + constant-time scalar multiplication (no side channel); RFC 6979.
- **On secp256k1:** not blocked — a signer/implementation defect.

### 1.3 Progressive BKZ — `hnp_lattice.recover_progressive()`
`recover_from_bias()` was refactored into `_build_lattice()` + `_extract()` so a progressive reducer can run
**LLL, then BKZ at increasing block sizes**, re-extracting and curve-checking after each stage, returning
early on the first stage that verifies. Every stage is bounded by an absolute-time `deadline` (no unbounded
recursion). Each stage records its block size, method, wall seconds, and verified flag.

### 1.4 Self-feeding bootstrap loop — `hnp_bootstrap.py` ("consume the leaks, loop to get more")
Two kinds of amplification, both curve-checked:
1. **Consume leaks until it cracks.** You rarely know how many leaked signatures the lattice needs, so the
   loop reduces on the signatures collected so far and, if `d` does not drop out, pulls in `step` more and
   retries — stopping the instant `d·G == Q` verifies. This reports the **minimum** number of leaks the
   instance actually needed. Hard-capped by a signature ceiling and a wall-clock budget.
2. **Consume `d` to get more secret.** One recovered key unlocks far more than itself: for every consumed
   signature, `k = s⁻¹(h + r·d) mod n` reconstructs the **full 256-bit nonce** from only the few leaked
   bits, each checked by `(k·G).x mod n == r`. A handful of leaked bits per signature becomes every complete
   nonce — dozens of times more secret material than was ever leaked.

### 1.5 Differential fault analysis (DFA) — `dfa.py`
A correct signature (nonce `k`) plus a faulty one (nonce `k+e`, `e` known or bounded) gives
`d = (h₂ − s₂·s₁⁻¹·h₁ − s₂·e) / (s₂·s₁⁻¹·r₁ − r₂) mod n`. If only a bound on `e` is known, search the range
and verify each candidate against `Q`.
- **Precondition:** a correct + a fault-injected signature on the same message.
- **Mitigation:** verify the signature before releasing it; redundant/checked computation.
- **On secp256k1:** not blocked — an implementation/hardware defect.

### 1.6 Pollard's rho — `weak_attacks.pollard_rho` (toy curves)
Generic `O(√order)` discrete-log. **Mitigation / secp256k1:** blocked — ~2¹²⁸ work at 256-bit prime order.

### 1.7 Pohlig–Hellman — `weak_attacks.pohlig_hellman` (toy curves)
Solve the DLP per prime-power factor of the group order and recombine by CRT. **secp256k1:** blocked — the
order is prime, so there is nothing to factor.

### 1.8 Invalid-curve / small-subgroup — `weak_attacks.invalid_curve_attack` (toy oracle)
A static-ECDH oracle that skips point validation leaks `d mod ℓ` for small-order points on a wrong curve;
CRT recombines. **Mitigation / secp256k1:** blocked — validate every input point lies on the real curve.

---

## 2. Design — how methods are proposed, graded, and tested

The attacks are not hand-wired; they are discovered and graded by the reasoning stack, then dispatched to
the verifiers above. (Full detail in the spec; summary here.)

- **KB → graph.** Curated ECDSA facts (`facts.json`, `facts_math.json`) ingest into a namespace; edges
  (`propose_methods.build_edges`) form the forward attack graph, and preventive edges
  (`build_counter_edges`) form the defense/mitigation graph.
- **Grounded 18-node panel** (`grounded_panel.py`). The panel reconstructs the *real* forward chain to
  `private key recovery` as a multi-hop candidate with per-hop cited premises, and supplies **opposing**
  evidence (entry-node defenses) and **contested** evidence (intermediate path steps undermined by a
  mitigation). Provenance is carried from KB rows → edges → premises.
- **Gated dynamic logic** (`cpu_llm/reasoning/dynamic.py`, exposed on the public API as
  `reason_about(..., combine="dynamic")`). The 18 node readings are combined in a fixed order —
  **GATE** (deductive, evidential, abductive; AND/min) → **DEFEAT** (argumentation, nonmonotonic; veto) →
  **SUPPORT** (causal, inductive, analogical, fuzzy, probabilistic, … weighted mean, only if the gate
  passes) → **CONTEXT** (modal, temporal, spatial, … reported). Verdicts: `supported` / `contested` /
  `against` / `inconclusive`, and **`conflict=False` by construction** — this replaced the perpetual
  "conflict" that made the flat panel non-discriminative.
- **Close-guess engine** (`guess_engine.py`). Reverse-BFS from the goal (radius 4) yields *close*
  (graph-connected) hypotheses, each graded by `grounded_verdict` and then dispatched to the reuse / HNP /
  DFA verifier. A guess is marked **VERIFIED** only when its verifier returns `d·G == Q`.
- **Boundedness & honesty.** `index_write=False` everywhere; no hypothesis is promoted into the KB; every
  item stays `UNVERIFIED_HYPOTHESIS` until a deterministic check flips it. Every run writes a receipt under
  `output/ecdsa/graph/`.

---

## 3. Findings

All receipts live in `output/ecdsa/graph/`; `report.py` consolidates them into `output/ecdsa/REPORT.md`.

### 3.1 What recovers (verified by `d·G == Q`)
| method | instance | result |
|---|---|---|
| nonce reuse | real secp256k1 | recovered ✓ |
| HNP, generous leak | m=3/4/5, 156/146/136 MSBs known | recovered, exact ✓ |
| HNP, few bits (fpylll-BKZ) | m=50, **8** MSBs known | recovered ✓ (≈31 s) |
| DFA, known fault | real secp256k1 | recovered, exact ✓ |
| DFA, bounded fault (search) | real secp256k1 | true e found, recovered ✓ |
| Pollard rho | toy prime-order curve | recovered ✓ |
| Pohlig–Hellman | toy smooth curve | recovered ✓ |
| invalid-curve | toy oracle | recovered ✓ |
| close-guess engine | reuse + HNP under KB labels | 36 guesses → **17 verified** |

### 3.2 Bootstrap amplification (`hnp-bootstrap.json`)
The loop found the minimum leaks needed, then consumed `d` for every full nonce:
| leak / sig | cracked at | leaked bits in | secret bits out (key + all nonces) | amplification |
|---|---|---|---|---|
| 12 bit | 32 sigs | 384 | 8 448 | **22.0×** |
| 8 bit | 48 sigs | 384 | 12 544 | **32.7×** |

### 3.3 The low-bit boundary — honest negative result (`hnp-1-2-bits.json`)
We pushed toward 1–2 leaked bits per nonce (the genuinely hard, real-world regime). On this **single-core**
container, neither recovered within budget:
| leak | sigs | dim | LLL | then BKZ-20 | outcome |
|---|---|---|---|---|---|
| 2 bit | 160 | 162 | 570 s | 736 s | **not recovered** (BKZ-30 skipped at deadline) |
| 1 bit | 330 | 332 | 1098 s | 1494 s | **not recovered** (BKZ-30 skipped at deadline) |

**Why:** the *balanced* HNP lattice needs `n²`-scaled (512-bit) entries, so plain LLL alone costs 10–18 min
at these dimensions and leaves no room for the strong BKZ the low-bit regime demands; block-20 is far too
weak at dim 160–330. This is a compute boundary, not a claim that the method is wrong. **No case was
reported as a success.**

#### Verified feasibility floor (`hnp-floor.json`, recentered)
A dedicated sweep (`hnp_floor.py`) finds the lowest leak this single core can actually land, each success
checked by `d·G == Q`. Recentering the nonce bound (§3.2) was the lever that dropped the floor from 8 bits to
4:

| leak | sigs | dim | reduction that cracked it | wall | verified |
|---|---|---|---|---|---|
| 6 bit | 50 | 52 | LLL + BKZ-20 | 107 s | ✓ |
| 5 bit | 66 | 68 | LLL + BKZ-20 | 165 s | ✓ |
| 4 bit | 85 | 87 | LLL + BKZ-25 | 283 s | ✓ |
| 3 bit | 110 | 112 | LLL + BKZ-40 | stopped ~4.3 h | ✗ honest miss |
| 2 bit | 140 | 142 | — | not reached | ✗ not attempted |

**The verified floor is 4 leaked bits.** The 3-bit case is an honest miss: at dim 112 its single BKZ-40 tour
did not return, running ~5.5× past its 2800 s budget before we stopped it. Our deadline is checked only
*between* stages, so one long BKZ call can't be preempted — a harness limitation, not proof that 3 bits is
out of reach. The 2-bit case queued behind it never started.

### 3.4 Engineering gaps resolved
- Perpetual `conflict` in the flat 18-node panel → grounding + gated dynamic logic (conflict-free;
  discriminates true vs. false chains).
- Same mechanism graded differently by graph entry node → chain-aware `contested` verdict.
- Gated logic lived only in research drivers → promoted to core and exposed via
  `reason_about(combine="dynamic")` (opt-in, backward compatible).
- Pure-Python LLL too slow at the few-bit dimensions → fpylll LLL/BKZ with an exact-rational fallback.

---

## 4. On the compute budget — can we push lower?

The budget cap in the drivers is **our own wall-clock setting**, not an environment wall; it can be raised.
We did raise it — the 3-bit case was given 2800 s and we let its BKZ-40 tour run ~5.5× past that before
stopping it, and it still did not return. So raw time is demonstrably not the only lever, and 3-bit and below
is not simply "wait longer":

- **More signatures (margin) matters more than more time.** Below ~4 bits the practical signature count must
  sit comfortably above the information threshold `m ≈ 256/ℓ`; too few and no amount of BKZ finds the vector.
- **The dimension is the cost driver.** LLL/BKZ on `n²`-scaled 512-bit entries scales steeply with dimension
  (`≈ dim³` for LLL here), so more signatures also means a slower reduction — a real tension.
- **Stronger reduction needs a stronger tool.** Single-core enumeration BKZ tops out around block 40–45 in
  practice; the published low-bit records use **lattice sieving (G6K)** across many cores/GPU, which is not
  installed here.
- **≤1 bit is a different algorithm entirely.** At one bit or less the lattice stops being the right tool;
  the state of the art is **Bleichenbacher's FFT attack** (LadderLeak) — a large-memory, many-signature
  Fourier computation, not a lattice reduction. Reaching 1 bit "by increasing the budget" on this hardware is
  not realistic; it would need either a multi-core sieving cluster or a Bleichenbacher implementation.

**Where this landed:** the verified lattice floor on this single core is **4 leaked bits** (§3.3), reached by
recentering rather than by spending more time. Pushing to 3 bits would realistically need BKZ preemption (to
use the budget instead of blocking on one tour), more cores, or a sieve — not a longer leash. A
Bleichenbacher FFT demo on a reduced modulus is the right next build for the sub-1-bit regime — offered,
not assumed. We report only cases that actually verify `d·G == Q`.

---

## 5. Reproduce

```bash
cd tools/research/ecdsa
python hnp_lattice.py          # generous-leak HNP (self-contained)
python hnp_fewbits.py          # few-bit HNP (fpylll BKZ)   -> hnp-fewbits.json
python hnp_bootstrap.py        # consume-leaks loop + full-nonce recovery -> hnp-bootstrap.json
python hnp_floor.py            # feasibility-floor sweep    -> hnp-floor.json
python hnp_1_2_bits.py         # 1-2 bit attempt (honest negative) -> hnp-1-2-bits.json
python dfa.py                  # differential fault analysis -> dfa.json
python run_weak_attacks.py     # Pollard rho / Pohlig-Hellman / invalid-curve -> weak-attacks.json
python report.py               # consolidate every receipt  -> ../../../output/ecdsa/REPORT.md

cd ../../..
python -m pytest tests/test_ecdsa_recovery.py tests/test_dynamic_logic.py -q   # deterministic, no Postgres
```

Every recovery is checked against the public key. Everything is advisory, bounded, logged, and conditional
on a defect — it does not break the ECDLP.

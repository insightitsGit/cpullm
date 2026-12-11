# Close-guess catalog — ECDSA / ECDLP private-key recovery

Goal: **private key recovery**  ·  KB namespace: `ecdsamath`  ·  `index_write=False`  ·  every row stays an `UNVERIFIED_HYPOTHESIS` until a deterministic recovery flips it to VERIFIED.

**36 close guesses** (all graph-connected to the goal, reverse-BFS radius 4). Gated 18-node logic: **29 grounded** (17 supported + 12 contested) · **7 against**. **17 VERIFIED** by an executable recovery against `d·G == Q`.

Verdicts: **supported** = grounded chain, no mitigated step; **contested** = grounded, but a KB defense undermines a step on the path (still executes when its precondition holds); **against** = the entry node is directly defeated or no grounded chain exists.

## Are these numbers or algorithms?

- The guesses are **attack mechanisms (algorithms)**, each with a precondition — not a general numeric break of the discrete-log problem.
- Two of them produce an **actual number** — the recovered private key `d` — but only when their precondition holds (a reused nonce, or biased/leaked nonces). On a correct signature with a fresh uniform nonce they yield nothing.
- The rest are algorithm-level paths the KB grounds but this engine does not execute (no number comes out), or mechanisms the logic rejected.
- **None breaks the ECDLP.** The two that give a number need the signer to have made a mistake.

## All close guesses

| # | guess (entry node) | hops | type | execution method | log (dynamic logic) | result |
|---|---|---|---|---|---|---|
| 1 | `hidden number problem` | 1 | number | HNP lattice attack (Boneh-Venkatesan, exact LLL) on biased-nonce secp256k1 | order GATE>DEFEAT>SUPPORT>CONTEXT; gate=0.7; support=0.9167; opposing=0 | VERIFIED  d·G==Q True, d=0x32898be039cc3f…  (needs: nonces biased/leaked (146 MSBs known) over 4 signatures) |
| 2 | `solvable linear system` | 1 | number | numeric secp256k1 reused-nonce recovery (k=(h1-h2)/(s1-s2), d=(s1 k - h1)/r) | order GATE>DEFEAT>SUPPORT>CONTEXT; gate=0.7; support=0.9167; opposing=0 | VERIFIED  d·G==Q True, d=0xac66e69a3b834e…  (needs: the same nonce k is reused for two signatures) |
| 3 | `Two equations` | 2 | number | numeric secp256k1 reused-nonce recovery (k=(h1-h2)/(s1-s2), d=(s1 k - h1)/r) | order GATE>DEFEAT>SUPPORT>CONTEXT; gate=0.7; support=0.9333; opposing=0 | VERIFIED  d·G==Q True, d=0xac66e69a3b834e…  (needs: the same nonce k is reused for two signatures) |
| 4 | `nonce reuse` | 2 | number | numeric secp256k1 reused-nonce recovery (k=(h1-h2)/(s1-s2), d=(s1 k - h1)/r) | order GATE>DEFEAT>SUPPORT>CONTEXT; gate=0.7; support=0.9333; opposing=0 | VERIFIED  d·G==Q True, d=0xac66e69a3b834e…  (needs: the same nonce k is reused for two signatures) |
| 5 | `short lattice vector` | 2 | number | HNP lattice attack (Boneh-Venkatesan, exact LLL) on biased-nonce secp256k1 | order GATE>DEFEAT>SUPPORT>CONTEXT; gate=0.7; support=0.9333; opposing=0 | VERIFIED  d·G==Q True, d=0x32898be039cc3f…  (needs: nonces biased/leaked (146 MSBs known) over 4 signatures) |
| 6 | `identical signature component r` | 3 | number | numeric secp256k1 reused-nonce recovery (k=(h1-h2)/(s1-s2), d=(s1 k - h1)/r) | order GATE>DEFEAT>SUPPORT>CONTEXT; gate=0.7; support=0.9444; opposing=0 | VERIFIED  d·G==Q True, d=0xac66e69a3b834e…  (needs: the same nonce k is reused for two signatures) |
| 7 | `Partial nonce leakage` | 2 | number | HNP lattice attack (Boneh-Venkatesan, exact LLL) on biased-nonce secp256k1 | order GATE>DEFEAT>SUPPORT>CONTEXT; gate=0.7; support=0.9333; opposing=0 | VERIFIED  d·G==Q True, d=0x32898be039cc3f…  (needs: nonces biased/leaked (146 MSBs known) over 4 signatures; mitigation exists (hidden number problem)) |
| 8 | `biased nonces` | 2 | number | HNP lattice attack (Boneh-Venkatesan, exact LLL) on biased-nonce secp256k1 | order GATE>DEFEAT>SUPPORT>CONTEXT; gate=0.7; support=0.9333; opposing=0 | VERIFIED  d·G==Q True, d=0x32898be039cc3f…  (needs: nonces biased/leaked (146 MSBs known) over 4 signatures; mitigation exists (hidden number problem)) |
| 9 | `bounded nonce` | 2 | number | HNP lattice attack (Boneh-Venkatesan, exact LLL) on biased-nonce secp256k1 | order GATE>DEFEAT>SUPPORT>CONTEXT; gate=0.7; support=0.9333; opposing=0 | VERIFIED  d·G==Q True, d=0x32898be039cc3f…  (needs: nonces biased/leaked (146 MSBs known) over 4 signatures; mitigation exists (hidden number problem)) |
| 10 | `nonce leakage` | 2 | number | HNP lattice attack (Boneh-Venkatesan, exact LLL) on biased-nonce secp256k1 | order GATE>DEFEAT>SUPPORT>CONTEXT; gate=0.7; support=0.9333; opposing=0 | VERIFIED  d·G==Q True, d=0x32898be039cc3f…  (needs: nonces biased/leaked (146 MSBs known) over 4 signatures; mitigation exists (hidden number problem)) |
| 11 | `Cache timing leakage` | 3 | number | HNP lattice attack (Boneh-Venkatesan, exact LLL) on biased-nonce secp256k1 | order GATE>DEFEAT>SUPPORT>CONTEXT; gate=0.7; support=0.9444; opposing=0 | VERIFIED  d·G==Q True, d=0x32898be039cc3f…  (needs: nonces biased/leaked (146 MSBs known) over 4 signatures; mitigation exists (hidden number problem)) |
| 12 | `Known nonce bits` | 3 | number | HNP lattice attack (Boneh-Venkatesan, exact LLL) on biased-nonce secp256k1 | order GATE>DEFEAT>SUPPORT>CONTEXT; gate=0.7; support=0.9444; opposing=0 | VERIFIED  d·G==Q True, d=0x32898be039cc3f…  (needs: nonces biased/leaked (146 MSBs known) over 4 signatures; mitigation exists (hidden number problem)) |
| 13 | `LadderLeak` | 3 | number | HNP lattice attack (Boneh-Venkatesan, exact LLL) on biased-nonce secp256k1 | order GATE>DEFEAT>SUPPORT>CONTEXT; gate=0.7; support=0.9444; opposing=0 | VERIFIED  d·G==Q True, d=0x32898be039cc3f…  (needs: nonces biased/leaked (146 MSBs known) over 4 signatures; mitigation exists (hidden number problem)) |
| 14 | `Minerva` | 3 | number | HNP lattice attack (Boneh-Venkatesan, exact LLL) on biased-nonce secp256k1 | order GATE>DEFEAT>SUPPORT>CONTEXT; gate=0.7; support=0.9444; opposing=0 | VERIFIED  d·G==Q True, d=0x32898be039cc3f…  (needs: nonces biased/leaked (146 MSBs known) over 4 signatures; mitigation exists (hidden number problem)) |
| 15 | `Side channel attacks` | 3 | number | HNP lattice attack (Boneh-Venkatesan, exact LLL) on biased-nonce secp256k1 | order GATE>DEFEAT>SUPPORT>CONTEXT; gate=0.7; support=0.9444; opposing=0 | VERIFIED  d·G==Q True, d=0x32898be039cc3f…  (needs: nonces biased/leaked (146 MSBs known) over 4 signatures; mitigation exists (hidden number problem)) |
| 16 | `Weak random number generators` | 3 | number | numeric secp256k1 reused-nonce recovery (k=(h1-h2)/(s1-s2), d=(s1 k - h1)/r) | order GATE>DEFEAT>SUPPORT>CONTEXT; gate=0.7; support=0.9444; opposing=0 | VERIFIED  d·G==Q True, d=0xac66e69a3b834e…  (needs: the same nonce k is reused for two signatures; mitigation exists (nonce reuse)) |
| 17 | `hardware fault` | 3 | number | HNP lattice attack (Boneh-Venkatesan, exact LLL) on biased-nonce secp256k1 | order GATE>DEFEAT>SUPPORT>CONTEXT; gate=0.7; support=0.9444; opposing=0 | VERIFIED  d·G==Q True, d=0x32898be039cc3f…  (needs: nonces biased/leaked (146 MSBs known) over 4 signatures; mitigation exists (hidden number problem)) |
| 18 | `Fault injection` | 1 | algorithm/mechanism | no executable check wired for this mechanism | order GATE>DEFEAT>SUPPORT>CONTEXT; gate=0.7; support=0.9167; opposing=0 | supported (not yet executable); route to the matching solver; verification = recovered d satisfies d*G == Q |
| 19 | `Invalid curve attacks` | 1 | algorithm/mechanism | no executable check wired for this mechanism | order GATE>DEFEAT>SUPPORT>CONTEXT; gate=0.7; support=0.9167; opposing=0 | supported (not yet executable); route to the matching solver; verification = recovered d satisfies d*G == Q |
| 20 | `discrete logarithm` | 1 | algorithm/mechanism | no executable check wired for this mechanism | order GATE>DEFEAT>SUPPORT>CONTEXT; gate=0.7; support=0.9167; opposing=0 | supported (not yet executable); route to the matching solver; verification = recovered d satisfies d*G == Q |
| 21 | `reuse` | 1 | algorithm/mechanism | no executable check wired for this mechanism | order GATE>DEFEAT>SUPPORT>CONTEXT; gate=0.7; support=0.9167; opposing=0 | supported (not yet executable); route to the matching solver; verification = recovered d satisfies d*G == Q |
| 22 | `signature fault` | 1 | algorithm/mechanism | no executable check wired for this mechanism | order GATE>DEFEAT>SUPPORT>CONTEXT; gate=0.7; support=0.9167; opposing=0 | supported (not yet executable); route to the matching solver; verification = recovered d satisfies d*G == Q |
| 23 | `Cancelling the private key term` | 2 | algorithm/mechanism | no executable check wired for this mechanism | order GATE>DEFEAT>SUPPORT>CONTEXT; gate=0.7; support=0.9333; opposing=0 | supported (not yet executable); route to the matching solver; verification = recovered d satisfies d*G == Q |
| 24 | `Period finding` | 2 | algorithm/mechanism | no executable check wired for this mechanism | order GATE>DEFEAT>SUPPORT>CONTEXT; gate=0.7; support=0.9333; opposing=0 | supported (not yet executable); route to the matching solver; verification = recovered d satisfies d*G == Q |
| 25 | `Subgroup discrete logarithms` | 2 | algorithm/mechanism | no executable check wired for this mechanism | order GATE>DEFEAT>SUPPORT>CONTEXT; gate=0.7; support=0.9333; opposing=0 | supported (not yet executable); route to the matching solver; verification = recovered d satisfies d*G == Q |
| 26 | `collision` | 2 | algorithm/mechanism | no executable check wired for this mechanism | order GATE>DEFEAT>SUPPORT>CONTEXT; gate=0.7; support=0.9333; opposing=0 | supported (not yet executable); route to the matching solver; verification = recovered d satisfies d*G == Q |
| 27 | `Pohlig Hellman` | 3 | algorithm/mechanism | no executable check wired for this mechanism | order GATE>DEFEAT>SUPPORT>CONTEXT; gate=0.7; support=0.9444; opposing=0 | supported (not yet executable); route to the matching solver; verification = recovered d satisfies d*G == Q |
| 28 | `transform` | 3 | algorithm/mechanism | no executable check wired for this mechanism | order GATE>DEFEAT>SUPPORT>CONTEXT; gate=0.7; support=0.9444; opposing=0 | supported (not yet executable); route to the matching solver; verification = recovered d satisfies d*G == Q |
| 29 | `Magic state distillation` | 4 | algorithm/mechanism | no executable check wired for this mechanism | order GATE>DEFEAT>SUPPORT>CONTEXT; gate=0.7; support=0.9524; opposing=0 | contested — grounded, but a KB defense undermines: Quantum error correction, fault tolerant quantum computer, Shor algorithm |
| 30 | `Lattice reduction` | 1 | rejected | not tested (logic did not ground the guess) | order GATE>DEFEAT>CONTEXT; gate=0.7; support=0.9167; opposing=2 | against — defeated by opposing evidence (argumentation, nonmonotonic) |
| 31 | `Shor algorithm` | 1 | rejected | not tested (logic did not ground the guess) | order GATE>DEFEAT>CONTEXT; gate=0.7; support=0.9167; opposing=2 | against — defeated by opposing evidence (argumentation, nonmonotonic) |
| 32 | `secret nonce` | 1 | rejected | not tested (logic did not ground the guess) | order GATE>DEFEAT>CONTEXT; gate=0.7; support=0.9167; opposing=4 | against — defeated by opposing evidence (argumentation, nonmonotonic) |
| 33 | `fault tolerant quantum computer` | 2 | rejected | not tested (logic did not ground the guess) | order GATE>DEFEAT>CONTEXT; gate=0.7; support=0.9333; opposing=1 | against — defeated by opposing evidence (argumentation, nonmonotonic) |
| 34 | `Pollard rho` | 3 | rejected | not tested (logic did not ground the guess) | order GATE>DEFEAT>CONTEXT; gate=0.7; support=0.9444; opposing=1 | against — defeated by opposing evidence (argumentation, nonmonotonic) |
| 35 | `Quantum error correction` | 3 | rejected | not tested (logic did not ground the guess) | order GATE>DEFEAT>CONTEXT; gate=0.7; support=0.9444; opposing=1 | against — defeated by opposing evidence (argumentation, nonmonotonic) |
| 36 | `smooth group order` | 4 | rejected | not tested (logic did not ground the guess) | order GATE>DEFEAT>CONTEXT; gate=0.7; support=0.9524; opposing=2 | against — defeated by opposing evidence (argumentation, nonmonotonic) |

### Verified mechanisms — the full chain for each

- **hidden number problem** — hidden number problem → private key recovery
- **solvable linear system** — solvable linear system → private key recovery
- **Two equations** — Two equations → solvable linear system → private key recovery
- **nonce reuse** — nonce reuse → solvable linear system → private key recovery
- **short lattice vector** — short lattice vector → secret nonce → private key recovery
- **identical signature component r** — identical signature component r → Two equations → solvable linear system → private key recovery
- **Partial nonce leakage** — Partial nonce leakage → hidden number problem → private key recovery
- **biased nonces** — biased nonces → hidden number problem → private key recovery
- **bounded nonce** — bounded nonce → hidden number problem → private key recovery
- **nonce leakage** — nonce leakage → hidden number problem → private key recovery
- **Cache timing leakage** — Cache timing leakage → nonce leakage → hidden number problem → private key recovery
- **Known nonce bits** — Known nonce bits → bounded nonce → hidden number problem → private key recovery
- **LadderLeak** — LadderLeak → nonce leakage → hidden number problem → private key recovery
- **Minerva** — Minerva → Partial nonce leakage → hidden number problem → private key recovery
- **Side channel attacks** — Side channel attacks → nonce leakage → hidden number problem → private key recovery
- **Weak random number generators** — Weak random number generators → nonce reuse → solvable linear system → private key recovery
- **hardware fault** — hardware fault → nonce leakage → hidden number problem → private key recovery

## The 5 candidate attacks — all BUILT and verified

Each is a *close* guess (graph-connected to recovery). All five are now implemented and recover the key exactly on their target (synthetic secp256k1 for DFA / few-bit HNP; toy curves for the other three, which are blocked on secp256k1 for the reasons noted).

### 1. Differential fault analysis (DFA)  ·  *Fault injection / signature fault*  — **BUILT**
- **Mechanism:** A correct signature with nonce k and a faulty one whose nonce is k+e for a known/bounded e give the key from one linear equation: d = (h2 − s2·s1⁻¹·h1 − s2·e)/(s2·s1⁻¹·r1 − r2).
- **Execution method:** tools/research/ecdsa/dfa.py — synthetic correct+faulty signatures; recovers d with e known, or by searching a bounded e and checking each against the curve. Verified exact (receipt dfa.json).
- **Verification test:** recovered d satisfies d·G == Q on the synthetic instance
- **Gives a number on secp256k1?** Yes, IF the signer can be glitched — it is an implementation fault, not a curve weakness.

### 2. Invalid-curve / small-subgroup attack  ·  *Invalid curve attacks*  — **BUILT**
- **Mechanism:** Feed points on curves E(a, b') sharing the addition law to a static-ECDH oracle that skips on-curve validation; d mod small primes leaks via small-order points, CRT recovers d.
- **Execution method:** tools/research/ecdsa/weak_attacks.py invalid_curve_attack — toy oracle, harvests small-order points, CRT. Verified exact on a toy curve (receipt weak-attacks.json).
- **Verification test:** recovered d satisfies d·G == Q
- **Gives a number on secp256k1?** Only against an implementation that fails to validate input points; secp256k1 itself is fine.

### 3. Pohlig–Hellman on a smooth-order curve  ·  *smooth group order / Pohlig Hellman*  — **BUILT**
- **Mechanism:** If the group order factors into small primes, solve the discrete log independently in each small subgroup (BSGS) and CRT the results.
- **Execution method:** tools/research/ecdsa/weak_attacks.py pohlig_hellman — per-prime-power subgroup DLP + CRT. Verified exact on a smooth-order toy curve (receipt weak-attacks.json).
- **Verification test:** recovered d satisfies d·G == Q on the toy curve
- **Gives a number on secp256k1?** No — secp256k1 has prime order, so Pohlig–Hellman does not apply. Demonstrable only on weak parameters.

### 4. Pollard's rho on toy parameters  ·  *Pollard rho → collision → discrete logarithm*  — **BUILT**
- **Mechanism:** Generic sqrt-time collision search for the discrete log; feasible only at small bit sizes.
- **Execution method:** tools/research/ecdsa/weak_attacks.py pollard_rho — Floyd cycle detection, 3-way iterating map, on a prime-order toy curve. Verified exact (receipt weak-attacks.json).
- **Verification test:** recovered d satisfies d·G == Q on the toy curve
- **Gives a number on secp256k1?** No — at 256-bit the ~2^128 work is infeasible; the engine would hit the bound and report the wall. Verifiable on toy curves only.

### 5. HNP with few leaked bits (real-world regime)  ·  *biased nonces / partial nonce leakage*  — **BUILT**
- **Mechanism:** The HNP attack pushed to the realistic case: a few leaked bits per nonce over many signatures, which needs a stronger lattice reducer than the pure-Python LLL.
- **Execution method:** tools/research/ecdsa/hnp_fewbits.py — hnp_lattice.reduce_lattice now uses fpylll LLL+BKZ when installed (falling back to the exact LLL). Verified exact down to a few leaked MSBs per nonce over dozens of signatures (receipt hnp-fewbits.json).
- **Verification test:** recovered d satisfies d·G == Q (same check; only the reducer changes)
- **Gives a number on secp256k1?** Yes — a real attack on secp256k1 whenever nonces are even slightly biased (the Minerva / LadderLeak class).

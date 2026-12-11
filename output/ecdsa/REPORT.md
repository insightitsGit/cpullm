# ECDSA / ECDLP attack & reasoning — consolidated report

Generated from the receipts in `output/ecdsa/graph/`. Every recovery is checked against `d·G == Q`; everything is advisory (`index_write=False`, `UNVERIFIED_HYPOTHESIS` until the curve check verifies it). **No result breaks the ECDLP** — each real-curve attack needs the signer or implementation to be defective.

## Scorecard

- **Attack mechanisms built: 6**
- **Successful (key recovered + verified): 6 / 6**
- On real secp256k1 (conditional on a defect): **3** — nonce reuse, HNP/biased nonce, DFA
- On toy/weak parameters (blocked on secp256k1): **3** — Pollard rho, Pohlig–Hellman, invalid-curve
- **Resolved: 6 / 6** — every mechanism has a standard, known mitigation (below)
- Close-guess engine: **36 guesses → 17 verified** (the reuse + HNP mechanisms under their KB labels)

## Every attack, result, and resolution

| attack | target | key recovered? | precondition | resolution (mitigation) | on secp256k1 |
|---|---|---|---|---|---|
| nonce reuse | real secp256k1 | YES ✓ | the same nonce used for two signatures | unique per-message nonce; deterministic nonces (RFC 6979) | not blocked (signer defect) |
| HNP / biased nonce | real secp256k1 | YES ✓ | a few nonce bits leaked/biased over many signatures | unbiased RNG + constant-time scalar multiplication (no side channel) | not blocked (signer/impl defect) |
| differential fault analysis | real secp256k1 | YES ✓ | a correct + a fault-injected signature | fault detection; verify the signature before releasing it; redundant computation | not blocked (impl/hardware defect) |
| Pollard's rho | toy curve | YES ✓ | small group order | use a large (256-bit) prime-order curve | BLOCKED: ~2^128 work at 256-bit |
| Pohlig-Hellman | toy curve | YES ✓ | smooth (small-factor) group order | use a prime-order curve | BLOCKED: secp256k1 order is prime |
| invalid-curve | toy oracle | YES ✓ | a service that uses a point without validating it is on the curve | validate every input point lies on the real curve | BLOCKED: point validation |

## Verified runs (from each receipt)

- HNP (generous leak): m=3, 156 MSBs known → verified=True, exact=True
- HNP (generous leak): m=4, 146 MSBs known → verified=True, exact=True
- HNP (generous leak): m=5, 136 MSBs known → verified=True, exact=True
- HNP (few bits, fpylll-BKZ(block=10)): m=50, 8 MSBs known → verified=True (30.9s)
- DFA (known fault e): verified=True, exact=True
- DFA (bounded e (search)): verified=True, exact=True
- Pollard rho (toy): secret=701 → recovered=701, verified=True
- Pohlig-Hellman (toy): secret=222 → recovered=222, verified=True
- Invalid-curve (toy): secret=513 → recovered=513, verified=True

## Bootstrap loop — consume leaks, loop to get more

A bounded loop grows the leaked-signature set until `d·G == Q`, then consumes `d` to reconstruct every full nonce (`k = s⁻¹(h + r·d)`, checked by `(k·G).x ≡ r`). A few leaked bits per signature become the key plus every complete nonce.

| leak | cracked at | leaked bits in | secret bits out | amplification |
|---|---|---|---|---|
| 12 bit | 32 sigs | 384 | 8448 | 22.0× |
| 8 bit | 48 sigs | 384 | 12544 | 32.7× |

## Low-bit boundary (honest)

- Feasibility-floor sweep: lowest leak recovered on this single core = **4 bit(s)** (verified `d·G == Q`).
- 2-bit, 160 sigs (dim 162): verified=False [fpylll-LLL:570.36s, fpylll-BKZ(block=20):735.68s, skipped:-s] — not claimed as success.
- 1-bit, 330 sigs (dim 332): verified=False [fpylll-LLL:1098.25s, fpylll-BKZ(block=20):1494.47s, skipped:-s] — not claimed as success.
- The balanced HNP lattice needs `n²`-scaled (512-bit) entries, so plain LLL dominates the budget at these dimensions; ≤1 bit is the domain of Bleichenbacher's FFT attack, not a lattice. See `docs/ecdsa-attack-methods-and-findings.md` §4.

## Engineering gaps resolved along the way

- 18-node panel reported perpetual `conflict` and decided nothing → grounding + gated dynamic logic (conflict-free, discriminates 5/5 true-vs-false).
- Same mechanism read differently by graph entry node → chain-aware `contested` verdict.
- HNP chain was a `plan` stub → real LLL attack (and fpylll BKZ for the few-bit regime).
- Fault-injection chain was not executable → DFA recovery.
- Three roadmap candidates were unbuilt → Pollard rho, Pohlig–Hellman, invalid-curve all built on toy curves.
- No regression tests for the new code → tests/test_ecdsa_recovery.py (18 tests, no DB/encoder needed).
- Panel + logic lived only in research drivers → `grounded_verdict` integration surface (+ public `reason_about(combine=...)`).

## How the reasoning stack judges these

The 18-node panel is grounded and combined by a gated dynamic logic (no perpetual conflict). Verdicts: **supported** (grounded, clean), **contested** (grounded, but a KB defense undermines a step — i.e. a mitigation exists), **against** (defeated / no chain). Every verified attack above is `contested` in the logic precisely because its mitigation is encoded in the KB — so 'successful attack' and 'resolved' are two sides of the same finding.

## Honest bottom line

- 6/6 attack mechanisms recover the key and verify on their target.
- 3 work on real secp256k1 **only** when the signer/implementation is defective (reused, biased/leaked, or fault-injected nonce); 3 need toy/weak curves and are blocked on secp256k1.
- All 6 are resolved by a standard, deployed mitigation. The engine recovers keys from mistakes and weak parameters; it does **not** solve the elliptic-curve discrete-log problem.

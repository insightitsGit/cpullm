# Suggested ECDSA key-recovery methods (engine-assembled, math-verified where exact)

Produced by `tools/research/ecdsa/propose_methods.py` from `app.hypothesize("private key recovery")` over the
clean `ecdsafacts` KB. These are **known** attacks — the value here is that the engine assembled each one from
its own cited facts and rendered it as a procedure, and that the one with an exact algebraic core is verified by
the engine's math node. Every method is an `UNVERIFIED_HYPOTHESIS` about applicability to a given target; the
math check proves the recovery arithmetic on the shown instance only.

## Method 1 — Private key recovery from a reused nonce  (math-verified)

**Steps (each a cited KB fact):**
1. A reused nonce produces a solvable linear system. `[ref:NguyenShparlinski2003]`
2. The solvable linear system yields the private key. `[ref:NguyenShparlinski2003]`

**Algorithm (instantiation of the chain):** given two signatures `(r, s1)`, `(r, s2)` on message hashes
`h1, h2` that reuse the same nonce `k` under group order `n`:
```
k = (h1 - h2) * (s1 - s2)^-1         (mod n)
d = (s1 * k - h1) * r^-1             (mod n)
```

**Engine verification (concrete instance, no curve needed):** `n=23, d=7, k=5, r=11, h1=3, h2=9` give
`s1=16, s2=8`. The recovered key must satisfy each signature identity `n | (s_i*k - h_i - r*d)`. The math node
computed, with exact fractions:
- `16*5 - 3 - 11*7 = 0`  → divisible by 23 ✓
- `8*5 - 9 - 11*7 = -46` → `-46 / 23 = -2` ✓

So the recovered `d=7` satisfies both signatures — the method is proven on this instance. **verified: true.**

## Method 2 — Private key recovery from a biased / partially-leaked nonce (hidden number problem)

1. Biased nonces (or partial nonce leakage) produce the hidden number problem. `[ref:BonehVenkatesan1996 / ref:NguyenShparlinski2003]`
2. The hidden number problem yields the private key (via lattice reduction, LLL/BKZ). `[ref:BonehVenkatesan1996]`

Panel consensus 0.88. Ready falsification test attached (vary nonce bias, check recovery rate). Not reduced to
exact arithmetic here (lattice reduction is not a closed-form the math node checks), so it is suggested, not
machine-verified.

## Method 3 — Private key recovery from fault / invalid-curve attacks

1. Fault injection enables private key recovery. `[ref:FaultAttacks]`
2. Invalid-curve attacks enable private key recovery. `[ref:BiehlMeyerMueller2000]`

Panel consensus 0.91 (top-ranked, conflict=false). Suggested; no closed-form arithmetic core.

## Method 4 — Quantum: via point multiplication (Shor)

1. Shor's algorithm requires point multiplication. `[ref:ProosZalka2003]`
2. Shor's algorithm yields the private key. `[ref:Shor1997]`

Links the quantum route; conditional on a fault-tolerant quantum computer (the KB also records the ~2330
logical-qubit requirement for a 256-bit curve). Suggested, not near-term.

## Honest caveats

- **Known, not novel.** Every method restates an established attack present in the KB facts.
- **One spurious method was produced and is excluded above:** *"Deterministic nonces → private key recovery"*
  (chaining "deterministic nonces reduce nonce reuse" + "nonce reuse enables recovery"). The chainer does **not
  track relation polarity**, so it treated a *preventive* (reduces) edge as contributing. Deterministic nonces
  (RFC 6979) are a *defense*, not an attack. This is a real limitation of the current chaining, and the panel did
  not catch it — worth fixing (respect negative/`reduces`/`undermines` edges when composing a path to a goal).
- The math node verifies **exact arithmetic only**; it has no modular-inverse route, so the verification above is
  framed as integer divisibility, which is equivalent and fully in-engine.

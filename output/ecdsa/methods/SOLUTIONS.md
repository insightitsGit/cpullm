# Suggested ECDSA key-recovery methods — multi-step algorithms assembled by the engine

Produced by `tools/research/ecdsa/propose_methods.py` over the clean `ecdsakb` KB (82 cited facts). The engine
reads its own relation graph and follows **forward, non-preventive** edges to the goal *private key recovery*,
emitting each simple path as a numbered algorithm with a citation per step. Preventive edges
(`undermines`/`decreases`/`constrains`) are excluded, so defenses (e.g. RFC 6979 deterministic nonces) are no
longer mis-chained into an attack — the spurious method from the previous run is gone.

These are **known** attacks. The value is that the engine assembles each as an ordered, cited procedure, and
that the one with an exact algebraic core is **verified by the engine's math node**. Advisory: every method is an
`UNVERIFIED_HYPOTHESIS` about applicability; the math check proves the recovery arithmetic on the shown instance
only; nothing is promoted or indexed.

## A. Recovery from a reused nonce — MATH-VERIFIED ✅

```
k = (h1 − h2)·(s1 − s2)^-1 mod n ;   d = (s1·k − h1)·r^-1 mod n
```
Concrete instance `n=23, d=7, k=5, r=11, h1=3, h2=9 → s1=16, s2=8`. The engine's math node confirmed the
recovered key satisfies both signature identities `n | (sᵢ·k − hᵢ − r·d)` with exact arithmetic:
`16·5−3−11·7 = 0` and `8·5−9−11·7 = −46 = −2·23`. **verified: true.**

## B. Side-channel / fault → hidden number problem → key  (panel 0.88–0.92)

Engine-assembled 3-step paths (all end at private key recovery via the HNP):
- **hardware fault → nonce leakage → hidden number problem → key** (panel 0.92, top)
- **side-channel attack → (partial) nonce leakage → HNP → key**
- **cache-timing leakage → (partial) nonce leakage → HNP → key**
- **LadderLeak / Minerva → partial nonce leakage → HNP → key**

Each step cited (Benger 2014 FLUSH+RELOAD, LadderLeak 2020, Minerva 2020, Boneh–Venkatesan 1996).

## C. The lattice mechanism behind the HNP (3-step)

**lattice reduction → short lattice vector → secret nonce → key.** This is the solver inside method B: LLL/BKZ
reduction yields a short vector, which reveals the nonce, which yields the private key.

## D. Classical ECDLP solvers (as algorithms)

- **Pollard rho → collision → discrete logarithm → key** (generic, √n time).
- **Pohlig-Hellman → subgroup discrete logarithms → discrete logarithm → key** — *requires a smooth group
  order*. The KB also records "a prime group order undermines Pohlig-Hellman" and "secp256k1 has a prime group
  order", so this method does **not** apply to secp256k1 — it is a method for curves of smooth/composite order.

## E. Quantum route (4-step build-up)

**magic state distillation → quantum error correction → fault-tolerant quantum computer → Shor's algorithm →
private key recovery.** The engine assembled the full fault-tolerance build-up. The KB records the cost gate:
breaking a 256-bit curve needs ≈2330 logical qubits / ≈1,000,000 physical qubits — i.e. not near-term.

## Honest limits

- **Known, not novel.** Every method restates an established attack present in the KB facts; the engine composes
  and (where exact) verifies them, it does not discover new cryptanalysis.
- **Applicability is unverified.** The panel consensus (~0.88) and the path structure say the chain is coherent
  and grounded, not that it breaks a given target. Only method A is machine-checked, and only on its toy instance.
- **Math scope.** The math node verifies exact arithmetic (`+ − × ÷`, factoring); it has no modular-inverse
  route, so method A's check is framed as integer divisibility (equivalent, fully in-engine). The lattice and
  quantum methods have no closed form the math node can check — they are suggested, not verified.

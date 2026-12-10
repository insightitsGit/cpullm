# ECDSA concept map, refined KB, and dual-node verification

This refines the ECDSA knowledge base down to the **mathematical definitions** of the scheme, then
checks the recovery math with **both** deterministic nodes the engine provides. It is a grounding and
verification record — not a new attack. Everything stays `UNVERIFIED_HYPOTHESIS`, `promotion=blocked`,
`index_write=False`; the recipes are known public techniques.

## 1. The ECDSA concept set, rooted in the math

The refined KB (`facts.json` + `facts_math.json`, namespace `ecdsamath`, 124 single-fact entries) now
encodes the scheme from its algebraic objects up, not just its attacks.

**Field & group**
- secp256k1 is a Weierstrass curve `y² = x³ + 7` over a prime field `F_p`, `p = 2²⁵⁶ − 2³² − 977`.
- The points form an abelian group under point addition; scalar multiplication `k·G` is repeated addition.
- The base point `G` has prime order `n`; cofactor 1.

**Keys**
- Private key `d`: a secret scalar in `[1, n−1]`.
- Public key `Q = d·G` (scalar multiplication). Inverting it (recovering `d` from `Q`) is the ECDLP,
  which *constrains* private-key recovery — the security assumption.

**Signing (the identity everything turns on)**
- Hash the message: `e = H(m)`. Pick a secret per-signature nonce `k`.
- `r = (k·G).x mod n`; `s = k⁻¹·(e + r·d) mod n`.
- Rearranged: **`s·k = e + r·d (mod n)`** ⟺ `k = s⁻¹e + (s⁻¹r)·d`. Two secrets (`k`, `d`), one equation.

**Why it is normally safe**
- A fresh uniform `k` per signature makes the system *underdetermined*: each signature adds one equation
  and one new unknown. That underdetermination *constrains* recovery (a defensive edge in the graph).

**How recovery becomes possible (nonce information leaks)**
- Reuse: same `k` ⟹ same `r` ⟹ two equations in `(k, d)` ⟹ the `d` term cancels on subtraction ⟹ solve.
- Bias / partial leak: a *bounded* `k` turns `k = u + t·d` into the Hidden Number Problem ⟹ lattice (LLL/BKZ).
- Side-channel / fault: the measurement that *produces* the bounded/known nonce bits feeding the HNP.

## 2. What refining the KB changed

Adding the definitional layer produced **mechanistically precise chains** that the old descriptive KB
could not, e.g. the reuse recipe now routes through the real algebra:

```
identical signature component r  ->  two equations  ->  solvable linear system  ->  private key recovery
Known nonce bits  ->  bounded nonce  ->  hidden number problem  ->  private key recovery
```

rather than jumping straight from "nonce reuse" to "recovery". See `methods-*.json` in this folder.

## 3. Dual-node verification (`math-verification.json`)

The two deterministic nodes play different, complementary roles. Receipt: all seven checks matched.

**Math node** — exact arithmetic (`ask(..., compute=True)`): confirms the *numbers*.

| Check | Result |
|---|---|
| `p = 2²⁵⁶ − 2³² − 977` equals the published secp256k1 field prime | ✅ `1157920892…834671663` |
| reuse residual `s₁k − h₁ − rd` on toy n=23 | ✅ `0` |
| reuse residual `s₂k − h₂ − rd` | ✅ `−46` ( `= −2·23`, divisible by n) |
| that residual ÷ n is an integer | ✅ `−2` |

**Derive node** — symbolic identity proof (`derive_node.derive`): confirms the *algebra*.

| Statement | Result |
|---|---|
| `(a + r·d) − (b + r·d) = a − b` — the `d` term cancels on subtraction (the reuse crux) | ✅ derived |
| `(s·k − h) − r·d = s·k − h − r·d` — regrouping is an identity | ✅ derived |
| `r·d = s·k − h` as a free-variable identity | ✅ correctly **refuted** (it is conditional, not universal) |

### Honest limits of the nodes (found, not worked around)

- The **derive node proves universal identities only**. It cannot "solve `s·k = e + r·d` for `d`" (a
  *conditional* equation), and its parser **collapses subscripted names** (`h1,h2 → h`; `s1,s2 → s`), so
  the two-signature system had to be expressed with single letters. The numeric recovery is therefore
  verified by the math node, not the derive node.
- The full secp256k1 numeric recovery with modular inverse was verified out-of-engine earlier
  (`scratchpad/secp256k1_reuse.py`): random 256-bit key, recovered exactly. The math node checks the
  divisibility form because it does not implement modular inverse.

## 4. Bottom line (unchanged by this refinement)

A better-grounded KB gives cleaner, more complete, more verifiable chains — it does **not** break
secp256k1. Every recovery path still depends on a *misuse* (reused/biased/leaked nonce). Given a public
key and correct signatures, none of these produce the private key.

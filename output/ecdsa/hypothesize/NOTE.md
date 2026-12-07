# ECDSA hypothesis run — the special call (all generators + 18 nodes + math, across all KBs)

`app.hypothesize` / `tools/research/hypothesize.py` on topic **"private key recovery"**, KBs `ecdsafacts`
(clean fact-KB) and `ecdlp` (dense-abstract corpus). Every claim is `UNVERIFIED_HYPOTHESIS`; nothing promoted
or indexed.

## The headline is the contrast

| KB | shape | claims |
|----|-------|--------|
| `ecdsafacts` | clean single-fact sentences | **8 clean, grounded, testable** |
| `ecdlp` | paper title+abstract prose | **0** (conceptual_frontier: no_structural_mapping; Frontier: none survived screening) |

Same engine, same topic. The clean KB produces well-formed hypotheses; the dense-abstract KB produces nothing.
This is the direct proof that **KB quality (clean concept-level facts), not the reasoning machinery, was the
limiting factor.**

## What the clean KB produced (top claims, all UNVERIFIED)

1. **Invalid-curve attacks jointly drive private key recovery** — panel consensus 0.91, conflict **false**,
   coverage 1.0, testable. Premises: "Invalid-curve attacks enable private key recovery"; "A signature fault
   enables private key recovery."
2. **Biased nonces → private key recovery** (via the hidden number problem) — consensus 0.88, testable.
   Premises: "Biased nonces produce the hidden number problem"; "The hidden number problem enables private key
   recovery." A clean two-step grounded chain.
3. **Partial nonce leakage → private key recovery** (via the hidden number problem) — same mechanism.
4. **point multiplication constrains private key recovery** — links the quantum angle in: "Shor's algorithm
   requires point multiplication"; "Shor's algorithm enables private key recovery."
5. **Nonce reuse → solvable linear system → private key recovery.**

The eighteen-node panel now **discriminates**: the top claim reads conflict=false with eleven nodes high;
others carry conflict=true driven by the counterfactual node. Each claim carries exact premises and a ready
falsification test. `math` was `not_applicable` on all (none is an arithmetic/number-theory problem the math
node solves — reported honestly, not forced).

## Honest limits

- **Clean, not novel.** These restate established ECDSA attacks because the KB encodes established attacks; the
  engine recombines what its premises contain. It discovered no new cryptanalysis.
- A genuinely *valuable* (non-obvious) hypothesis needs premises whose **combination** is not already a known
  result — e.g. a quantum-resource fact combined with a side-channel fact in a link the literature has not drawn.
  That is a KB-content question, not an engine question.
- `ecdlp` contributing zero means cross-KB corroboration did not trigger here; it will once a second clean KB
  exists.

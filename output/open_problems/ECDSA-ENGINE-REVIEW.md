# Review: was the engine used correctly on the ECDSA / Bitcoin discoveries?

**Short answer: no — and when corrected, ECDSA turns out to be a poor fit for the engine's discovery node.**

## What the earlier ECDSA runs actually did
- The ECDSA KB was `tools/research/ecdsa/facts.json`: **82 hand-written definitional one-liners** ("ECDSA is
  a digital signature algorithm."). Not real literature.
- The one Frontier call (`generate_hypotheses.py`) ran over that definitional KB. Its saved receipt
  (`output/ecdsa/hypothesize/orchestrated-run.json`) has an **empty `frontier` and zero `hypothesize`
  topics**: the engine's discovery node contributed *nothing*.
- The "leads" reported earlier came from my own Python ABC bridge over hand-built seed edges — **not** the
  engine. This is the same mistake later found in the biomed runs.

## Corrected runs — the real Frontier node over real literature
Using `frontier_discovery.py` with real arXiv abstracts (ingested as cited `SourceDocument`s) and the
engine's own `ask("Frontier: <topic>.", frontier={screen, deepen_top})`:

| Run | Abstracts | Relation edges | Scoped to topic | Hypotheses |
|---|---|---|---|---|
| **Biomed — temozolomide resistance** | 150 | 233 (~1.5/abs) | 103 | **40** |
| ECDSA — topic "private key" | 86 | 70 | 6 | 1 |
| ECDSA — topic "nonce" | 86 | 70 | 7 | 0 |
| ECDSA — topic "key recovery" | 200 | 101 (~0.5/abs) | 2 | 0 |

(Outputs: `output/open_problems/frontier_private_key/`, `frontier_nonce/`, `frontier_key_recovery/`.)

## Why ECDSA fails even with correct usage
1. **Sparse causal prose.** Crypto/ECDSA abstracts describe constructions, security proofs, lattices and
   implementations in mathematical/system language — not reusable "X increases/reduces/drives Y" mechanism
   sentences between recurring named quantities. Edge yield is ~0.5/abstract vs ~1.5 in biomedicine, and
   almost none anchor on the topic term.
2. **No dense recombinable graph.** The core causal facts (biased/reused nonce → private-key recovery) are a
   handful of canonical statements, not an interlocking web of thousands of molecular relations. Frontier
   needs many anchored edges to combine; ECDSA offers a few, and they are already textbook.
3. **It is a math/implementation domain.** This matches the original thesis from the other direction: the
   engine's value is *new connections in a mechanism-dense empirical field*. ECDSA key recovery is a
   proof/engineering problem whose answers are not latent recombinations in a literature graph.

## Verdict
- The earlier ECDSA "discoveries" were **not** genuine engine output; the engine's Frontier node produced
  nothing on a definitional KB (0 hypotheses).
- Run **correctly** over real literature, ECDSA still yields essentially nothing (0–1 shortage-level leads),
  because the domain lacks the dense causal-mechanism graph the node needs.
- This is consistent and honest: **biomedicine works (40 grounded hypotheses, one testable with 0 prior
  co-occurrence); ECDSA/Bitcoin does not.** The right use of the tool also tells us where it does not apply.

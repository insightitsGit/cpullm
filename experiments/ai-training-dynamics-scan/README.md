# AI training-dynamics scan — four grokking-sibling phenomena

**Status:** Completed scan · **Outcome: honest negative** (no new confirmable lead)
**Domain:** AI / deep-learning training dynamics
**Date:** 2026-12-20

## Goal
After the grokking finding, test whether the same engine pipeline yields testable
leads on four sibling training-dynamics phenomena, each run as its own process.

## Results (Frontier over ~130 arXiv abstracts each)

| Phenomenon | Anchor | Scoped edges | Hyps | Testable | Note |
|---|---|---:|---:|---:|---|
| **grokking** (prior) | `grokking` | 55 | 15 | **2** | confirmed experimentally |
| double descent | `double descent` | 17 | 3 | 0 | leads need semantic resolution |
| neural collapse | `neural collapse` | 18 | 0 | 0 | candidates malformed |
| neural collapse (re-anchor) | `within-class variability` | 0 | 0 | 0 | term too narrow |
| edge of stability | `edge of stability` | 9 | 0 | 0 | too few scoped edges |
| edge of stability (re-anchor) | `sharpness` | 36 | 2 | 1 | lead is weak (compute cost, not a mechanism) |
| superposition | `superposition` | 6 | 0 | 0 | term not relationally active |
| superposition (re-anchor) | `polysemanticity` | 16 | 0 | 0 | candidates did not pass screen |

The one testable lead found (sharpness): *"Explicit eigenvalue regularization may
increase the computational cost of SGD through sharpness-aware minimization"* —
a cost observation, not a mechanistic generalization claim, and not worth a confirming
experiment. Double descent produced three real but non-`testable` leads
(sparsity vs optimization-quantities as routes; optimal regularization as a mitigator).

## Honest conclusion

**Grokking was a genuine standout, not a representative hit.** Even within one hot
subdomain, the engine produces a grokking-quality testable lead only when the
phenomenon is (a) *tight* (papers discuss the same few mechanisms), (b) in a recent
*explosion* of papers making direct causal claims, and (c) anchored on a
*relationally-active* term. Grokking satisfied all three; these four did not (with the
anchors tried). Re-anchoring clearly helps — `edge of stability`→`sharpness` went from
9 to 36 scoped edges — so some of these may yield with further anchor search or a
larger/full-text corpus, but none reached grokking's bar in this pass.

This negative result is kept because it calibrates the method: the engine is a
*selective* hypothesis surfacer, not a fountain. Its value is the hits being
genuinely grounded and testable, not a high hit rate.

## Artifacts
Raw Frontier receipts (corpus + hypotheses with citations) under
`output/open_problems/frontier_{double_descent,neural_collapse,edge_of_stability,superposition,sharpness,within-class_variability,polysemanticity}/`.

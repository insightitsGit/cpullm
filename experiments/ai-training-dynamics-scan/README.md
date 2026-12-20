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

## Why 0 hypotheses? — KB validation (post-hoc diagnosis)

We graded every stored corpus with the engine's own `validate_kb` to find out *why*
the failures were empty. The decisive metric is **not** how much causal prose the
Frontier reader extracted — it is **topic coverage** (`topic_document_share`): the
fraction of documents that actually mention the anchor term.

| phenomenon | outcome | grade | relations | **topic-doc share** | exclude-suggested |
|---|---|---|---:|---:|---:|
| **grokking** | ✅ real finding | C | 107 | **0.73** | 28% |
| double descent | partial lead | C | 89 | **0.73** | 27% |
| sharpness | 1 weak lead | D | 106 | 0.39 | 61% |
| neural collapse | 0 hyps | D | 62 | 0.53 | 48% |
| edge of stability | 0 hyps | D | 65 | 0.42 | 58% |
| superposition | 0 hyps | D | **109** | **0.18** | 82% |
| within-class variability | 0 scoped | D | 77 | **0.21** | 79% |
| polysemanticity | 0 hyps | D | **117** | **0.25** | 75% |

**Relation count is a red herring.** Superposition (109) and polysemanticity (117)
extracted *more* relations than the grokking corpus that produced our confirmed
finding (107), yet yielded zero hypotheses. The engine was not starved for causal
prose — it was starved for causal prose *about the anchor*.

**It is a retrieval failure, not an engine failure.** The two topics that worked both
sit at ~0.73 coverage (grokking and double descent are tight, recently-coined terms —
almost every paper using the phrase is about the thing). The three hard failures pulled
corpora where 75–82% of papers never mention the anchor: "superposition" dragged in
quantum/physics hits; "polysemanticity" and "within-class variability" are described
with varied phrasing, so the exact string lands in few docs. Frontier reads plenty of
edges, but they are about *other* things, so nothing anchored on the topic survives
scoping → 0 scoped edges → 0 hypotheses.

**Actionable rule:** `topic_document_share ≥ ~0.7` → Frontier has something to chain;
`≤ ~0.5` → it is starved regardless of relation count. This makes `validate_kb` a cheap
pre-flight check: run it *before* spending Frontier compute, and when coverage is low,
fix the **retrieval query** (tighter, less-polysemous anchor), not the engine. It also
explains, mechanistically, the earlier "tight + explosion + relationally-active anchor"
heuristic: all three are ways of raising on-topic document density.

Full grades in `output/open_problems/KB_VALIDATION.json`; reproduce with
`python tools/research/open_problems/validate_kbs.py`.

## Artifacts
Raw Frontier receipts (corpus + hypotheses with citations) under
`output/open_problems/frontier_{double_descent,neural_collapse,edge_of_stability,superposition,sharpness,within-class_variability,polysemanticity}/`.
KB-validation grades: `output/open_problems/KB_VALIDATION.json`.

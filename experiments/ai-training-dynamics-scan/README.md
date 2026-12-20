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

## Follow-up — gated per-topic re-runs (confirmation of the diagnosis)

Per `experiments/DISCOVERY-PROTOCOL.md`, each previously-empty phenomenon was re-run in
its own isolated process with **tightened, category-restricted retrieval** and a
**coverage gate** (`validate_kb` must report `topic_document_share ≥ 0.70` before Frontier
runs). Same engine, same anchors — only the corpus changed.

| topic | coverage before→after | scoped edges | hyps before→after | testable? |
|---|---|---:|---|---|
| superposition | 0.18 → **0.985** | 6 → **36** | 0 → **8** | none |
| neural collapse | 0.53 → **1.00** | 18 → **28** | 0 → **2** | none |
| edge of stability | 0.42 → **0.95** | 9 → **22** | 0 → **2** | none |
| polysemanticity | 0.25 → 0.56/0.64 | — | gate FAIL (Frontier skipped) | — |

**Two independent conclusions:**

1. **The empty runs were retrieval, not the engine — confirmed.** Every topic that could
   clear the gate went from 0 hypotheses to several once the corpus was on-topic. The gate
   also blocked the one intrinsically low-density anchor (polysemanticity — a mention term,
   not a paper through-line), saving compute on a run that was empty before anyway.
2. **Coverage ≠ actionability.** Raising coverage reliably surfaces *more* hypotheses but
   not *testable* ones: all the new leads are `needs_semantic_resolution` / `needs_review`
   / contested tensions (real debates already live in the 2025 literature), none with a
   ready single experiment. `topic_document_share` and `lead_status=testable` are
   independent gates.

So the honest-negative headline stands and is now mechanistically explained: **grokking
remained the standout** not because the others had bad corpora (we fixed those) but
because grokking offered a tight, directly-testable mechanism and these phenomena offered
open tensions. The method is a *selective* surfacer of testable mechanisms, and the gate
is now a cheap pre-flight check that separates "corpus too thin" from "genuinely only
tensions here".

### Reframe: convergent re-derivations are engine-validity WINS, not failures

When we web-search a surfaced hypothesis and find it already exists in the literature,
that is **not** a failure of the engine — it is evidence the engine works. Working only
from ingested abstract prose, with no generative model, it independently re-derived a
*real published result*. Several of the "not novel" leads are exactly this:

- neural collapse → relative flatness → generalization  ⇒ NeurIPS 2025, arXiv:2509.17738
- superposition → universal power-law training dynamics  ⇒ arXiv:2602.01045
- superposition → adversarial vulnerability  ⇒ Elhage 2022 (2209.10652), arXiv:2508.17456
- optimal regularization mitigates double descent  ⇒ Nakkiran et al.

These are logged as **CONVERGENT ✓** in `experiments/HYPOTHESIS-LEDGER.md` and counted on
the engine-validity scoreboard. Two independent axes, never conflated: *convergent* (did
it re-derive real science? — a soundness check the engine keeps passing) vs *novel* (is it
unpublished? — the publishable prize). The coverage gate speaks to neither; it only
predicts whether the node will emit anything at all.

### Unscreened re-check of the empty topics

The two topics that produced nothing were re-checked with `screen=False` and wide limits
(up to 50) to rule out the conservative screen hiding a lead:

| topic | unscreened result | verdict |
|---|---|---|
| polysemantic | `insufficient_evidence`, `no_structural_mapping`, 4 scoped edges, 1 candidate | true empty |
| within-class variability | `insufficient_evidence`, `no_structural_mapping`, **0 scoped edges, 0 candidates** | true empty |

So neither is a screen artifact — those anchors simply form no chainable structure in their
corpora. (Probe: `tools/research/open_problems/probe_unscreened.py`; receipts
`output/open_problems/frontier_{polysemantic_v3,within-class_variability}/unscreened_raw.json`.)

**Tally.** Of the four re-run sibling phenomena, three cleared the gate and produced
hypotheses (superposition 8, neural collapse 2, edge of stability 2); only the
low-density `polysemanticity` anchor stayed empty — and unscreening confirms that is real,
not the screen. "Coverage" and "has a chainable structure" are distinct: a corpus can be
fully on-topic (within-class variability) yet still form no causal chain.

## Artifacts
Raw Frontier receipts (corpus + hypotheses with citations) under
`output/open_problems/frontier_{double_descent,neural_collapse,edge_of_stability,superposition,sharpness,within-class_variability,polysemanticity}/`
and the gated re-runs `frontier_{superposition_v2,neural_collapse_v2,edge_of_stability_v2,polysemantic_v3}/`
(each with its own `gate.json`). KB-validation grades: `output/open_problems/KB_VALIDATION.json`.
Protocol: `experiments/DISCOVERY-PROTOCOL.md`.

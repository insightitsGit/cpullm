# Realistic article pipeline (v2) — 2026-12-29

**Why v2.** The whole-branch audit (internal + an external GPT cross-check that converged with it)
showed the old pipeline aimed at the wrong target: *"novel discovery → article."* In saturated AI
that target is almost never reachable — 0 of 17 leads cleared the gate as a clean discovery. But the
same machinery reliably produces four *other* kinds of legitimate contribution. The fix is not to work
harder on novelty; it is to **classify what the run actually produced and lock the article's framing to
that tier** so nothing overclaims. Novelty becomes a *routing decision*, not a pass/fail.

## The output taxonomy (what we can honestly produce)
Every run is classified from its real result into exactly one tier. The tier fixes the allowed vocabulary.

| Tier | What it is | Example on branch | Allowed framing | Banned words |
|---|---|---|---|---|
| **T0 Discovery** | NOVEL + TESTABLE + reproduced; gate clears NOVEL | *(none yet)* | "new", "first", "discovery" | — |
| **T1 Reproduction / boundary** | reproduce a known effect, find where it breaks (regime-dependence / null) | BatchNorm, Adam–SGD, model-collapse, lottery | "reproduction", "boundary condition", "scope limit" | discovery, novel, first |
| **T2 Diagnostic / method** | a new *measurement* separating two explanations | reasoning-collapse 2-D, ICL fingerprint | "diagnostic", "method", "measurement" | discovery, proves, solves |
| **T3 Scoped prototype interaction** | a clean interaction in a minimal model, honestly bounded | grokking × misalignment, superposition double-edge | "interaction", "prototype", "in this setting" | law, general, discovery |
| **T4 Hypothesis + test plan** | cross-literature join; cannot be simulated; for experts | NFAT5 | "hypothesis", "proposed", "untested" | shown, demonstrated, found |
| **T5 Convergent confirmation** | corroborates a published-but-untested prediction | plasticity §5.3, Tsetlin | "corroborates", "quantifies", "confirms" | novel, independent discovery |

**Rule:** the word "discovery" (and "novel"/"first") appears in an article **only** at T0. Everything
else is named by its tier. This single rule removes the overclaiming the audit found.

## The stages
0. **Harvest a stated open problem** (the SOURCE). Prefer *genuinely-open-answer* gaps.
   Apply **"unrun ≠ unknown"**: a "future work" line can mean (a) answer unknown or (b) merely
   unsystematized. Down-rank (b). Ask: *is the answer already implied by existing results or the
   method's design rationale?*
1. **Gate A — score two numbers, not one:** `current_novelty` (is the answer already published?) AND
   `potential` (what tier could the *hard* next experiment reach?). Kill only if BOTH are low.
2. **Prototype** — minimal, falsifiable, multi-seed, honest CIs. Keep the null if it's a null.
3. **Classify the tier (T0–T5)** from the real result — before writing a word.
4. **Harden** only if T0–T3 and the effect survives a real-net / real-data / reference-impl check.
5. **Gate B — lock framing to the tier.** Required in every article: a **Prior-art & delta box**
   (closest published work + the exact thing this adds + the tier) and a **Next-experiment that would
   raise the tier**. Verify every prior-art citation exists (the GPT audit's cites were real, but LLM
   cites often aren't).
6. **Log a benchmark row** (hypothesis, timestamp, closest prior, exact delta, tier, reproduction
   status). This dataset is how we later measure whether the engine tells new from rediscovered.

## What "good pipeline" now means
- **Success is a correctly-tiered, honestly-framed contribution** — including a clean T1 null — not a T0.
- A run that ends "we reproduced X and it fails in regime Y" is a **win**, written as T1.
- The scarce T0 is pursued only where the harvester finds a genuinely-open-answer gap, or in
  cross-literature joins (where real gaps live), not by re-fishing saturated single-phenomenon ML.
- The engine/method itself is a separate, strong contribution (the GPT audit's main point): evaluate
  it against a conventional LLM-lit-review baseline on hypothesis quality, citation accuracy, and
  novelty-screening precision — that is its own paper, and the benchmark rows (step 6) are its data.

## One-line summary
Old pipeline: *find something new → write it up (→ overclaim).*
New pipeline: *run it honestly → classify what it is → frame to that tier → log it.*
Novelty is a router, not a gate; the article never claims above its verified tier.

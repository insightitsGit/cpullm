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

## The stages — six gates (external) × tier routing (ours)
The external audit proposed a 6-gate sequence; our tier taxonomy is how each gate decides. They merge:

| # | Gate (what must pass) | How we run it here |
|---|---|---|
| 0 | **Hypothesis generation** | Harvest a *stated* open problem (the SOURCE). Prefer genuinely-open-answer gaps. Apply **"unrun ≠ unknown"**: a "future work" line can mean (a) unknown or (b) merely unsystematized — down-rank (b). |
| 1 | **Prior-art screening** | Search the *closest existing work*, not keyword matches. **Verify every citation exists** (LLM cites often don't). Output `current_novelty` AND `potential` (tier the *hard* next experiment could reach) — kill only if both low. |
| 2 | **Novelty specification** | State **exactly what is new, and which KIND**: mechanism / theorem / measurement / experimental result / application. "Vague interesting relationship" is not a specification. |
| 3 | **Falsification design** | Define the experiment that could prove it **wrong** before running it. Pre-state what result would kill the claim. |
| 4 | **Independent validation** | Multiple seeds, settings, architectures, and where possible an independent implementation / real net / real data. A toy-only result cannot graduate past T3/T4. |
| 5 | **Classify tier + publication decision** | Assign T0–T5 from the *real* result. **Publish only when evidence supports the claim's strength AND scope** — and lock the article's vocabulary to the tier (no "discovery"/"novel" below T0). Each article carries a prior-art+delta box (naming the KIND from gate 2) and a tier-raising next experiment. |
| 6 | **Log a benchmark row** | hypothesis, timestamp, closest prior, exact delta (+KIND), tier, reproduction status. The dataset that later measures whether the engine tells new from rediscovered. |

## Non-negotiable principle: a novel *hypothesis* ≠ a novel *discovery*
An interesting mathematical model is **not** evidence that the relationship holds in real systems.
This is the single most important rule, and it is enforced structurally by the tiers:
- A clean minimal-model interaction with no real-system test is **T3/T4** (prototype / hypothesis) —
  framed as "in this setting" / "proposed", never "shown in real systems".
- It becomes **T0 (discovery)** only after gate 4 validates it on an independent / real system.
- The grokking, superposition, RL, ICL and reasoning papers are model-level → they are **T3/T4 until a
  real-system test clears gate 4**, no matter how clean the math.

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

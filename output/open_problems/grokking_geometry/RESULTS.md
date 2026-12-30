# A1 grokking-geometry: transformer falsification — RESULTS

**Date:** 2026-12-30
**Tier outcome:** **T1 — architecture boundary / honest negative result** (pre-registered downgrade path)
**Claim under test (A1, previously T3 on an MLP):** *Muon's grok-speed advantage over AdamW increases
with the geometric misalignment M between the train and validation low-loss regions.*

## Headline

On a **1-layer transformer** (modular addition mod p=59, d=128, wd=1.0, matched 15 000-step budget),
the A1 claim **fails**. Muon shows **no grok-speed advantage at all** — it never groks within budget on
any of 22 runs, while AdamW groks cleanly at sufficient data fraction. The relationship found on the MLP
does **not transfer** to the transformer. This triggers the pre-registered **KILL → DOWNGRADE to T1**
condition in `FALSIFICATION.md`.

## What was run

- **22 runs**, serial, resumable, 15 000 steps each, 1-layer transformer with MultiheadAttention + MLP.
- **Primary axis (random split):** train fraction ∈ {0.35, 0.45, 0.55} × {AdamW, Muon} × 3 seeds = 18.
- **Secondary axis (structured split):** `block_sum` holdout at fixed frac=0.5 × {AdamW, Muon} × 2 seeds = 4.
- **Direct misalignment M** = 1 − mean cos(∇θ L_train, ∇θ L_val) over the memorization phase
  (train_acc ≥ 0.9 > test_acc) — the measured geometric quantity, not the train-fraction proxy.
- LRs: AdamW 1e-3, Muon 2e-2 (pilot-calibrated; **one LR per optimizer** — see limitations).

## Results against the pre-registered conditions

**1. Manipulation check — PASSES.** The `block_sum` split genuinely raises measured misalignment versus
the random split: M = 1.21 (block_sum, n=4) vs 1.02 (random, n=18); Mann–Whitney p = 0.002. So the design
*can* produce a range of M, and M is a real measured quantity — the test is valid in principle.

**2. Grokking outcomes.**

| group | grokked / n |
|---|---|
| AdamW, random | 5 / 9 (all at frac ≥ 0.45) |
| Muon, random | **0 / 9** |
| AdamW, block_sum | 0 / 2 |
| Muon, block_sum | 0 / 2 |
| **total** | **5 / 22** |

AdamW groks at step 4 250–9 300 for frac ∈ {0.45, 0.55}. **No Muon run ever groks.** Muon's test
accuracy **plateaus** (e.g. ~0.72 at frac 0.55, ~0.55 at frac 0.45) and is flat — not still climbing —
from step 10 000 to 15 000, so the censoring is informative, not merely budget-truncated.

**3. The advantage A = grok_step(AdamW) − grok_step(Muon).** Muon is right-censored in every pair
(grok > 15 000), so A is at most grok(AdamW) − 15 000, which is **negative in all 5 definable pairs**
(upper bounds −5 700 to −10 750 steps). Muon is strictly **slower**, not faster. A *positive* A–M
association — the whole point of the T0 claim — is therefore impossible on this architecture. **KILL.**

## Verdict and tier

Per the pre-registered conditions decided before running:

- **KILL (claim false on transformer):** met — no positive A–M association; Muon has a *negative* advantage.
- **Manipulation check:** passed (so the failure is a real finding, not an invalid design).
- **Pre-registered path:** *"interaction holds on the MLP (old result) but NOT on the transformer →
  architecture boundary, written honestly as such"* → **T1**.

This is **not a T0 discovery** and is **not** published as one. It is a correctly-tiered honest negative:
the optimizer-advantage-governed-by-geometry relationship is **MLP-specific** under these conditions and
does not generalize to a 1-layer transformer.

## Honest limitations

- **One LR per optimizer** (pilot-calibrated). Muon's plateau could be partly LR-dependent; it is flat and
  stable rather than diverging, which argues against gross LR mis-tuning, but an LR sweep for Muon on the
  transformer is not done. The claim is scoped to these LRs.
- **15 000-step budget.** Muon is plateaued, not climbing, so a longer budget is unlikely to rescue a
  *speed* advantage, but very-long-horizon grokking is untested.
- **One task / architecture / width** (modular addition mod 59, 1-layer transformer, d=128). The boundary
  is demonstrated here, not mapped across depths/widths/tasks.
- `block_sum` pairs do not grok for either optimizer, so they inform the manipulation check and the
  general grokking difficulty, not the optimizer comparison.

## Relation to prior work

Muon accelerating grokking on MLPs, and grokking as a train/val geometry phenomenon, are both known. The
specific A1 claim — that the *optimizer's advantage is governed by a directly-measured geometric quantity* —
would have been the novel part. This run shows it does **not** hold on a transformer, which is itself a
useful, publishable boundary: it tells future work the MLP result is architecture-specific.

## Artifacts

- `sweep/*.json` — 22 per-run records (trajectory, grok_step, measured M, accuracies).
- `ANALYSIS.json` — manipulation check, grok counts, paired advantage, verdict.
- `fig_grok_transformer_boundary.png` — (A) grok outcomes, (B) manipulation check, (C) Muon plateau.
- `analyze_sweep.py`, `plot_sweep.py`, `run_sweep.py`, `grok_geom.py` — reproducible pipeline.

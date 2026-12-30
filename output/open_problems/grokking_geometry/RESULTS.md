# A1 grokking-geometry: transformer falsification — RESULTS

**Date:** 2026-12-30 (updated same day after a fairness control)
**Claim under test (A1, previously T3 on an MLP):** *Muon's grok-speed advantage over AdamW increases
with the geometric misalignment M between the train and validation low-loss regions.*

> ## ⚠️ CORRECTION (supersedes the original conclusion below)
> The original run concluded a **T1 architecture boundary** ("Muon never groks the transformer"). A
> follow-up **weight-decay/LR control** (`muon_lr_control.py`, `muon_lr/MUON_LR_CONTROL.json`) shows that
> conclusion was **confounded by weight decay**. The sweep held wd=1.0 for both optimizers, but Muon's
> grokking advantage is known (our own MLP §5.2) to live at **low** weight decay and to degrade at wd≥1.0.
> At wd≤0.5 **Muon groks the transformer at all 8 tested (lr×wd) settings** (grok 1350–2600 steps, test
> acc up to 0.98), often *faster* than AdamW did at wd=1.0.
>
> **Corrected verdict: there is NO architecture reversal and NO established boundary.** The A1 transformer
> test was confounded (wd=1.0 handicaps Muon), so it does **not** settle whether the optimizer×misalignment
> *interaction* holds on a transformer. That requires a **matched, optimizer-appropriate-wd** transformer
> factorial, which is **future work**. The honest status of A1-on-transformers is **OPEN / not-yet-tested**,
> not "falsified." The material below is kept for provenance; read it through this correction.

## Headline (ORIGINAL — see correction above)

On a **1-layer transformer** (modular addition mod p=59, d=128, **wd=1.0**, matched 15 000-step budget),
Muon never groks within budget on any of 22 runs, while AdamW groks cleanly at sufficient data fraction.
**This turned out to be a weight-decay artifact (see correction), not an architecture boundary.**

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

## Verdict and tier (CORRECTED)

The original pre-registered reading fired a KILL at wd=1.0. The weight-decay control overturns that
reading: wd=1.0 is a setting the MLP work already flagged as bad for Muon, so the "KILL" was measured on
a **handicapped Muon**, not a fair comparison.

- **No architecture reversal.** Muon groks the transformer at wd≤0.5 across all tested LRs (control).
- **No established boundary.** The A1 transformer factorial is confounded by weight decay and does not
  settle whether the interaction holds on a transformer.
- **Honest status: OPEN.** A1-on-transformers is **not yet tested** at matched, optimizer-appropriate
  weight decay — that is the real next experiment, not a T0/T1 verdict.

This is **not a T0 discovery**, and (after the control) **not** a clean negative either — it is an
*inconclusive, confounded* test, reported as such. The one firm thing it adds: a cautionary methods point
— **weight decay must be optimizer-appropriate before comparing optimizers for grokking**, or you will
manufacture a spurious "Muon fails" result (exactly what happened here before the control).

## Honest limitations

- **The headline comparison was confounded by weight decay (wd=1.0).** The control (wd≤0.5) rescues Muon
  fully. This is the dominant caveat and the reason the boundary claim was withdrawn.
- **One LR per optimizer** in the main sweep (pilot-calibrated). The control added an LR×wd grid for Muon.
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

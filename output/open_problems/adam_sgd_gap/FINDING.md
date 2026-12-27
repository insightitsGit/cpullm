# FINDING — Discovery #12: Is the Adam-vs-SGD generalization gap real or a tuning artifact?

**Status: UNVERIFIED_HYPOTHESIS.** Overparameterized linear regression + a small MLP; not a claim about any
deployed optimizer/network.

## The reconciliation
Wilson et al. ("the gap is real — adaptive methods pick worse solutions") and the tuning camp ("tune Adam and
the gap vanishes") are **both right, and both incomplete**. The gap is **real but a tunable consequence of
adaptivity, mediated by the solution norm** — the optimizer *label* is a bystander once you account for *which
interpolator* it selects.

## What the simulation shows (ADAM.json, fig_adam.png)
A custom optimizer with an **adaptivity dial a** (a=0 → momentum SGD, a=1 → Adam; identical otherwise) lets us
sweep the SGD↔Adam implicit bias continuously. LR is auto-picked per setting so every model **interpolates**,
isolating the implicit bias (which solution), not optimization speed.

1. **The gap is a smooth function of adaptivity.** Overparameterized linear regression: test MSE rises
   monotonically 0.30 (SGD) → 0.50 → 0.84 → 1.45 → 2.92 (Adam) as a goes 0 → 1, while the solution norm ‖w‖
   rises 1.64 → 3.11 in lockstep. All models reach train MSE ~1e-14 (true interpolation).
2. **Test error collapses onto the solution norm.** Across *all* linear runs (adaptivity sweep + an AdamW
   weight-decay sweep), corr(test MSE, ‖w‖) = **+0.99** — every run lands on one curve. The MLP collapse is
   corr(test error, ‖w‖) = **+1.00**. Test error is a function of the selected norm, regardless of the
   optimizer label.
3. **The gap is real (not merely tuning).** At matched interpolation, full Adam is clearly worse (linear 2.92
   vs 0.30; MLP 0.70 vs 0.90 accuracy) — Wilson's observation reproduced. But it is **controllable**: dial
   adaptivity down and it closes smoothly.
4. **Weight decay (AdamW) is a real but blunt knob.** Decoupled decay on full Adam barely moves the norm
   (3.11 → 3.04) and the test MSE (2.92 → 2.87) in these minimal settings, because uniform shrinkage hits
   signal and nuisance coordinates alike — it lowers the norm without fully recovering SGD's *direction*.

## Interpretation
The quantity that governs generalization here is **which interpolator the optimizer selects, summarized by the
solution norm** — a classic implicit-regularization story. Adaptivity (per-coordinate preconditioning) pushes
the selection toward a larger-norm solution that amplifies low-signal coordinates. So:
- **Wilson (real gap):** correct — full Adam genuinely selects a worse solution.
- **Tuning camp (artifact):** correct — the gap is a tunable consequence of adaptivity, not an immutable
  optimizer property; reduce adaptivity (or otherwise control the selected norm) and it closes.
- **AdamW (weight decay):** a real but blunt lever on the norm; helpful, not a full fix in these settings.

## Honest scope / prior art
Two minimal models (linear regression, small MLP), full-batch training, synthetic nuisance-feature structure
chosen to expose adaptivity's cost. The "test error ~ solution norm" collapse is a correlation within a
controlled ensemble, not a causal law, and real networks have richer implicit biases. Wilson et al. (2017),
AdamW (Loshchilov & Hutter 2019), and the tuning studies (Choi et al. 2019) are prior art; the contribution is
a single **adaptivity dial** that renders the gap a continuous, tunable function plus the norm-mediation collapse.

## Files
- Code: `tools/research/open_problems/adam_sgd_gap/` (adam_sim.py, adam_plot.py).
- Data: `ADAM.json`. Figure: `fig_adam.png`. Scan: `SCAN.md`.

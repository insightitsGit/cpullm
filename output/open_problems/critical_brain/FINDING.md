# FINDING — Discovery #14: Do power-law avalanches prove the brain is critical?

**Status: UNVERIFIED_HYPOTHESIS.** Toy generative models (branching processes + a stochastic surrogate); not a
claim about any real neural recording.

## The reconciliation
The critical-brain defenders ("power-law avalanches + scaling show cortex is critical") and the skeptics
(Touboul & Destexhe: "power laws arise from non-critical stochastic processes too") are **both right about their
own claim**, and the dispute resolves methodologically. Supplying the **non-critical control** that Destexhe &
Touboul (2020) noted was missing: power-law exponents alone do **not** separate critical from non-critical, but
the **crackling-noise scaling relation γ = (α−1)/(τ−1) plus avalanche-shape collapse DO** flag a stochastic
power-law mimic — so criticality is a falsifiable claim, provided the scaling battery is reported against
matched non-critical controls.

## What the simulation shows (CB.json, fig_cb.png)
Three generators, 200k avalanches each: **A** critical branching (mean offspring m=1), **B** subcritical
branching (m=0.9), **C** a stochastic mimic (avalanche size and duration drawn from *independent* power laws,
random temporal profiles — the Touboul–Destexhe surrogate).

| condition | τ | α | γ_measured | γ_predicted | Δγ/γ | shape residual |
|---|---|---|---|---|---|---|
| A critical | 1.50 | 1.79 | 1.80 | 1.59 | **0.13** | **0.049** |
| B subcritical | 1.74 | 2.13 | 1.64 | 1.52 | 0.07 | 0.044 |
| C stochastic mimic | 1.55 | 1.99 | **−0.19** | 1.80 | **1.10** | **0.165** |

1. **Exponents don't separate them.** All three give textbook-looking power-law exponents (τ≈1.5–1.7,
   α≈1.8–2.1). A naive power-law detector is fooled by the stochastic mimic — Touboul & Destexhe's point,
   reproduced.
2. **The scaling relation catches the mimic.** The genuinely critical process satisfies γ_measured ≈
   γ_predicted (Δγ/γ = 0.13), but the stochastic mimic is flat (γ_measured ≈ 0 vs predicted 1.8; Δγ/γ = 1.10) —
   because its size and duration are statistically independent, there is no crackling-noise coupling. The test
   discriminates.
3. **Shape collapse agrees.** The avalanche-shape residual is ~3× larger for the mimic (0.165 vs ~0.045),
   independently flagging it.
4. **Honest limitation:** the weakly-subcritical process (m=0.9, near the critical point) passes the battery —
   the test separates critical-vs-acritical-stochastic, not fine distance-to-criticality (B's cutoff is visible
   in its size distribution, however).

## Interpretation
- **Touboul & Destexhe (exponents insufficient):** correct — exponents alone cannot distinguish the stochastic
  surrogate from criticality.
- **Critical-brain defenders (criticality is testable):** correct — the scaling relation + shape collapse flag
  the surrogate decisively, so the hypothesis is falsifiable.
- **Resolution (the missing control):** report the scaling relation and shape collapse *with matched
  non-critical controls*; a power-law exponent is a screening step, not evidence of criticality.

## Honest scope / prior art
Toy generators (not real neural data), finite avalanche ranges, one subcritical setting, MLE exponent estimates.
Touboul & Destexhe (2010, 2017, 2020), Friedman et al. (2012) and the crackling-noise framework (Sethna) are
prior art; the contribution is the explicit **non-critical control battery** that Destexhe & Touboul flagged as
missing — showing the scaling + shape test separates a stochastic power-law surrogate from genuine criticality.

## Files
- Code: `tools/research/open_problems/critical_brain/` (cb_sim.py, cb_plot.py).
- Data: `CB.json`. Figure: `fig_cb.png`. Scan: `SCAN.md`.

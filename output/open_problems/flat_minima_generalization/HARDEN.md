# HARDEN — Discovery #10: Do flat minima cause generalization?

**Status: UNVERIFIED_HYPOTHESIS.** Three stress tests of the gauge-coordinate reconciliation.
Minimal homogeneous ReLU model; not a claim about any deployed network.

## H1 — Architecture robustness (fig_flat_harden.png, panel A)
The raw-collapse / adaptive-immune decoupling is not an artifact of one width or depth. Re-running the
core protocol (trained correlation → correlation after the Dinh rescaling attack) across three
architectures:

| architecture | raw: trained → attacked | adaptive: trained → attacked |
|---|---|---|
| 2-layer, width 6  | +0.54 → **+0.15** | +0.76 → +0.75 |
| 2-layer, width 20 | +0.40 → **+0.09** | +0.51 → +0.52 |
| 3-layer, 10-8     | +0.62 → **+0.19** | +0.72 → +0.68 |

Raw sharpness decouples under attack in every case; adaptive (scale-invariant) sharpness is immune —
including at **depth 3**, which has rescaling symmetries at two hidden layers (more gauge DOFs).

## H2 — The falsifiable bound (panel B)
The paper's key prediction — *deviation from balancedness bounds how much raw sharpness can mislead* —
made quantitative. For each model and injected-imbalance level, the relative discrepancy between raw
sharpness and the balanced-representative sharpness, |S_raw − S_balanced| / S_balanced, tracks the
imbalance with a **log-log slope of +1.06 (R² = 0.66)** — i.e. the mis-prediction grows roughly
*proportionally* to imbalance. Imbalance is a usable, measurable bound on gauge inflation.

## H3 — Invariance is what matters, not luck (panel C)
Is the result just "pick a second measure that happens to work"? No. Comparing three normalizations under
the attack (function & generalization identical):

| measure | trained | attacked |
|---|---|---|
| raw (no normalization)            | +0.41 | **+0.13** |
| adaptive (ASAM, per-coordinate |θ|) | +0.52 | **+0.52** |
| decoy (global-norm, NOT invariant)  | +0.33 | **+0.09** |

The decoy — perturbation scaled by the *global* weight RMS — is a plausible "normalized" sharpness but is
**not** invariant to per-unit rescaling. It collapses under the attack just like raw. Only the genuinely
scale-invariant measure survives. The reconciliation hinges on **gauge invariance**, not on an arbitrary
rescaling of the perturbation.

## Takeaway
The core claim survives architecture changes (incl. depth), yields a quantitative imbalance→mis-prediction
bound, and is specifically about invariance rather than an incidental measure choice. Honest scope
unchanged: minimal model, perturbation-based sharpness, correlation within a controlled ensemble; decisive
test remains empirical on real trained networks.

## Files
- Code: `tools/research/open_problems/flat_minima_generalization/` (flat_harden.py, flat_harden_plot.py).
- Data: `HARDEN.json`. Figure: `fig_flat_harden.png`.

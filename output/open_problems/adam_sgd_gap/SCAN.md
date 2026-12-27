# SCAN — Discovery #12: Is the Adam-vs-SGD generalization gap real, or a tuning artifact?

**Status: UNVERIFIED_HYPOTHESIS** (minimal models; not a claim about any deployed network/optimizer).

## The debate
- **Wilson et al. (2017), "The Marginal Value of Adaptive Gradient Methods":** adaptive methods (Adam) find
  solutions that generalize *worse* than SGD, even at similar/better training loss. Constructed examples where
  adaptive methods provably pick a bad interpolator.
- **Loshchilov & Hutter (2019), AdamW:** part of the gap is an artifact of how L2/weight decay couples with
  Adam's per-coordinate scaling; decoupling it (AdamW) lowers Adam's test error and decorrelates LR/WD.
- **Choi et al. (2019); "On Empirical Comparisons of Optimizers":** with careful tuning (incl. ε, LR schedule)
  Adam matches SGD — the gap is largely a tuning artifact.
- **Recent (2026) LLM-pretraining work:** attributes the gap to large *effective* learning rates; clipped-SGD
  closes much of it; weight decay's effect is minor there.

No consensus paper settles it: the gap is real in some setups, an artifact in others.

## Novel reconciliation (the hypothesis)
The gap is **neither purely real nor purely an artifact** — it is a property of the
**(optimizer × implicit-regularization) pair**, not the optimizer label. The mediator is *which interpolator*
each optimizer selects among the many that fit the training data, summarized by the **solution norm**:
- SGD's implicit bias → small-ℓ2-norm interpolator → good generalization.
- Vanilla Adam's per-coordinate preconditioning → a different (larger/mis-shaped-norm) interpolator → worse.
- **Decoupled weight decay (AdamW) is a direct knob on that norm:** turning it up moves Adam's selected
  solution back toward SGD's small-norm solution, closing the gap.

Prediction: across optimizers and WD settings, **test error is a function of the selected solution norm**, not
of the optimizer identity. Control the norm (AdamW) and the gap vanishes; the "optimizer" is a bystander once
the implicit regularization it induces is matched.

## Simulable design
1. **Overparameterized linear regression** with a planted sparse-in-a-rotated-basis teacher (d >> n), many
   interpolators. Train SGD, Adam, AdamW (WD sweep) to interpolation; measure test MSE and ‖w‖. Show SGD picks
   low-norm/good, Adam picks higher-norm/worse, AdamW-with-WD recovers SGD. Collapse: test error vs ‖w‖ is one
   curve across all optimizers.
2. **Small MLP on a synthetic 2-class task** (the Wilson-style setting): SGD generalizes, Adam overfits a
   spurious coordinate; AdamW closes it. Confirm the norm-mediation holds beyond the linear case.

## Engine role
Per the documented engine audit, the lead is reasoning + simulation + web novelty check; the CPU-LLM engine is
a coverage scaffold on ML-methodology prose, not the lead generator.

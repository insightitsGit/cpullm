# FINDING — Discovery #11: How does BatchNorm actually help?

**Status: UNVERIFIED_HYPOTHESIS.** Deep MLP on MNIST; not a claim about any deployed network.

## The reconciliation
Ioffe's "BN reduces internal covariate shift (ICS)" and Santurkar's "BN smooths the loss landscape" are
**both incomplete**. A 2×2-style factorial on a deep MLP shows the optimization benefit is carried by
**gradient conditioning — the maximum stable learning rate** — of which loss-smoothing is one facet, while
**ICS is a bystander**: equal across plain/BN and freely inflatable without cost.

## What the simulation shows (BN.json, fig_bn.png)
Deep MLP (7×64, ReLU), MNIST; plain vs BN, plus a noisy-BN sweep that injects non-stationary activation
noise (raises ICS) at fixed BN. Metrics: ICS (Santurkar gradient-shift def), loss-landscape roughness
(loss variation along the step), optimization speed (steps to a loss threshold), max stable LR.

1. **BN does not reduce ICS, yet trains far better.** plain vs BN have essentially **equal ICS**
   (0.106 vs 0.099), but BN reaches the loss threshold **9× faster** (613 → 67 steps) and is stable at
   **≥100× the learning rate** (plain fails to make fast progress at any tested LR; BN stable to LR 1.0).
   ICS cannot explain the benefit — exactly Santurkar's point, reproduced.
2. **Tripling ICS is free.** Holding BN fixed and injecting noise raises ICS 3.3× (0.10 → 0.32) with
   **speed essentially flat** (67 → 83 steps). Speed only degrades once the noise is large enough to also
   **destroy landscape smoothness** (roughness blows up); ICS and smoothness are coupled by the noise knob,
   but in the moderate regime ICS rises alone, at no cost.
3. **Gradient conditioning predicts speed; ICS and raw smoothness barely do.** Across all runs,
   |corr(speed, max-stable-LR)| = **0.81**, versus |corr(speed, ICS)| = 0.22 and
   |corr(speed, loss-smoothness)| = 0.25. The dominant causal variable is how large a stable step the
   geometry permits.

## Interpretation (three-way reconciliation)
- **Ioffe (ICS):** a bystander. Equal across plain/BN; can be tripled without cost.
- **Santurkar (smoothing):** real but partial. BN *is* smoother (loss-var 0.069 vs 0.112), and smoothing is
  one route to a larger stable step — but you can roughen the loss (moderate noise) without slowing
  training, so smoothing is not the whole story.
- **Length–direction decoupling / auto-tuned LR (Kohler 2018; Arora et al. 2019):** best supported here.
  BN's well-conditioned, well-scaled gradients permit a large stable learning rate, and that is what tracks
  optimization speed. BN's gift is conditioning; smoothing is a facet of it; ICS is incidental.

## Honest scope / prior art
One architecture (deep MLP), one dataset (MNIST), perturbation-based smoothness, and the noise knob couples
ICS with smoothness (so the ICS sweep is clean only in the moderate regime). Santurkar (2018) already
refuted the ICS story and proposed smoothing; Kohler/Arora proposed length–direction decoupling. The
contribution is a single controlled factorial that **ranks the three explanations** against optimization
speed and lands on conditioning, with a simulable diagnostic.

## Files
- Code: `tools/research/open_problems/batchnorm_ics/` (bn_sim.py, bn_plot.py).
- Data: `BN.json`. Figure: `fig_bn.png`. Scan: `SCAN.md`.

# How does BatchNorm actually help? ICS is a bystander; gradient conditioning carries the benefit

**Discovery #11** — Amin Parva, Independent Researcher. Status: **UNVERIFIED_HYPOTHESIS** (deep MLP on
MNIST; not a claim about any deployed network).

## The debate
- **Ioffe & Szegedy (2015):** BN works by reducing internal covariate shift (ICS).
- **Santurkar et al. (2018):** no — BN has similar/worse ICS; it smooths the loss landscape.
- **Kohler 2018 / Arora et al. 2019:** length–direction decoupling / auto-tuned learning rate.

## The reconciliation
A controlled factorial on a deep MLP ranks the three against optimization speed:
- **ICS is a bystander** — plain vs BN have equal ICS (0.11 vs 0.10) but BN trains 9× faster at ≥100× the
  LR; and tripling ICS (noisy-BN) costs nothing until the noise also destroys smoothness.
- **Smoothing is real but partial** — BN is smoother, but you can roughen the loss without slowing training.
- **Gradient conditioning (max stable LR) carries the benefit** — it predicts optimization speed (|r|=0.81)
  far better than ICS (0.22) or raw smoothness (0.25).

BN's gift is well-conditioned gradients that permit a large stable step; smoothing is a facet of that; ICS
is incidental.

## Files
- `how-does-batchnorm-actually-help.pdf` / `.html` — the article (3pp).
- `fig_bn.png` — 3-panel figure (plain-vs-BN · noisy-BN ICS sweep · predictor ranking).
- Code: `tools/research/open_problems/batchnorm_ics/` (bn_sim.py, bn_plot.py).
- Data: `output/open_problems/batchnorm_ics/` — BN.json; SCAN.md + FINDING.md alongside.

## Reproduce
```
python tools/research/open_problems/batchnorm_ics/bn_sim.py
python tools/research/open_problems/batchnorm_ics/bn_plot.py
```

## Honest scope
One architecture (deep MLP), one dataset (MNIST), sampled sharpness/ICS, and a noise instrument that
couples ICS with smoothness (clean only in the moderate regime). Ranking of correlations, not causal proof.
Santurkar / Kohler / Arora are prior art; the contribution is the single controlled ranking + a simulable
diagnostic.

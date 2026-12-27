# Do flat minima cause generalization? The sharpness–generalization link lives on the balanced manifold

**Discovery #10** — Amin Parva, Independent Researcher. Status: **UNVERIFIED_HYPOTHESIS** (minimal model;
not a claim about any specific deployed network).

## The question
Flatness/SAM says flat minima generalize better (and it works empirically). Dinh et al. (2017) proved raw
sharpness is reparameterization-dependent — ReLU rescaling a→αa, b→b/α leaves the function unchanged while
making the Hessian arbitrarily sharp — so sharpness can't *cause* generalization. Why does flatness work
if it's gauge-dependent?

## The reconciliation
The sharpness→generalization link is carried by a **gauge coordinate**: the per-unit **imbalance**
ρ = ‖a‖²−b² (conserved under gradient flow). Raw sharpness predicts generalization **only on the balanced
submanifold (ρ≈0) that optimizers occupy**. Dinh's attack injects imbalance to leave that manifold. A
scale-invariant (ASAM-style) sharpness quotients out the gauge and stays predictive. Both camps are right
in their own regime.

## What the simulation shows (minimal homogeneous 2-layer ReLU net, 35 trained models)
- The rescaling is an **exact** function symmetry — max functional change 4×10⁻¹⁶.
- **Trained models are near-balanced** (mean imbalance 0.66); there raw sharpness predicts generalization
  error at **r=+0.48** (adaptive +0.61).
- **Dinh attack** (function & generalization error identical): raw-sharpness correlation collapses
  **+0.48→+0.23**; adaptive sharpness immune **+0.61→+0.60**.
- **Imbalance is the gauge coordinate**: sweeping it, raw predictiveness decays monotonically (+0.47→+0.18)
  while adaptive stays flat (~+0.59).

## Files
- `flat-minima-do-they-cause-generalization.pdf` / `.html` — the article (3pp).
- `fig_flat.png` — 3-panel figure (trained scatter · Dinh-attack bars · imbalance sweep).
- Code: `tools/research/open_problems/flat_minima_generalization/` (flat_sim.py, flat_plot.py).
- Data: `output/open_problems/flat_minima_generalization/` — FLAT.json; SCAN.md + FINDING.md alongside.

## Reproduce
```
python tools/research/open_problems/flat_minima_generalization/flat_sim.py
python tools/research/open_problems/flat_minima_generalization/flat_plot.py
```

## Honest scope
Minimal linear-teacher model, one symmetry (ReLU rescaling), sharpness via random perturbation (not full
Hessian). Scale-invariant measures (ASAM, relative flatness, BAR) and imbalance conservation (Du 2018) are
prior art; the contribution is the unifying geometric picture + a simulable diagnostic. Decisive test is
empirical: check on real trained networks that deviation from balancedness bounds raw-sharpness prediction
error.

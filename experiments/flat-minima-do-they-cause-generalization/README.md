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

## Hardening (§5)
- **H1 architecture robustness**: the raw-collapse / adaptive-immune pattern holds across 2-layer widths
  6 & 20 and a 3-layer net (raw +0.54/+0.40/+0.62 → +0.15/+0.09/+0.19 under attack; adaptive essentially
  unchanged), including depth 3 with two hidden-layer rescaling symmetries.
- **H2 falsifiable bound**: |S_raw − S_balanced|/S_balanced tracks imbalance with log-log slope +1.06
  (R²=0.66) — mis-prediction grows ~proportionally to imbalance.
- **H3 invariance, not luck**: a decoy global-norm normalization collapses under attack like raw
  (+0.33→+0.09); only the genuinely scale-invariant (ASAM) measure survives (+0.52→+0.52).

## Real-network test (§6, MNIST)
A GPT-style API can't be used — the claim is about loss-landscape geometry (weights/Hessian/imbalance),
which needs white-box weights. So we tested on **real MNIST classifiers** (homogeneous no-bias ReLU MLP,
24 nets via the Keskar batch-size knob). The gauge *mechanism* transfers:
- rescaling is an **exact** symmetry (logit drift 1.5×10⁻⁵);
- **measure invariance**: a function-preserving rescaling moves raw sharpness by a median **562%** but
  adaptive sharpness by **5%**;
- **gauge-fragility**: raw sharpness predicts the gap (r=+0.86), but the gauge move erases it (r→+0.26) —
  Dinh's critique reproduced on real nets;
- **imbalance bound** holds (log-log slope +0.86, R²=0.56).
Honest scope: confirms the mechanism, not a flatness–generalization *law* (adaptive doesn't out-predict in
this batch-confounded ensemble).

## Files
- `flat-minima-do-they-cause-generalization.pdf` / `.html` — the article (5pp: §5 Hardening, §6 real-net MNIST test).
- `fig_flat.png` — main figure; `fig_flat_harden.png` — hardening; `fig_flat_mnist.png` — real-net test.
- Code: `tools/research/open_problems/flat_minima_generalization/` (flat_sim, flat_plot, flat_harden, flat_harden_plot, mnist_flat, mnist_flat_plot).
- Data: `output/open_problems/flat_minima_generalization/` — FLAT.json, HARDEN.json, MNIST_FLAT.json; SCAN/FINDING/HARDEN/REAL_NET.md alongside.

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

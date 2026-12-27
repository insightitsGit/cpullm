# FINDING — Discovery #10: Do flat minima cause generalization?

**Status: UNVERIFIED_HYPOTHESIS.** Minimal homogeneous (ReLU) model; not a claim about any deployed network.

## The reconciliation
Flatness-based generalization (Keskar, SAM) and Dinh et al.'s "sharp minima can generalize" are **both
right, in different regimes**, because the sharpness→generalization link is carried by a **gauge
coordinate**: the per-unit *imbalance* ρ = ‖a‖²−b² of the ReLU rescaling symmetry (a→αa, b→b/α leaves the
function unchanged). Raw sharpness predicts generalization **only on the balanced submanifold that
optimizers occupy**; Dinh's counterexample injects imbalance to leave that manifold. A scale-invariant
(ASAM-style) sharpness quotients out the gauge and stays predictive.

## What the simulation shows (FLAT.json, fig_flat.png)
Homogeneous 2-layer ReLU net f(x)=B·relu(Ax); ensemble of 35 genuinely-trained models (varied n, weight
decay, noise → generalization error 0.001–0.475). Sharpness = finite-difference random-perturbation
(SAM-style); adaptive = same with per-parameter |θ| scaling (ASAM); imbalance = RMS of ‖a_j‖²−b_j².

1. **The rescaling is an exact function symmetry** — max |f_before−f_after| = 4×10⁻¹⁶. So it changes
   sharpness while leaving the function and the generalization error identical.
2. **Where optimizers sit, flatness works.** Trained models have small imbalance (mean 0.66), and raw
   sharpness predicts generalization error at **r = +0.48** (adaptive +0.61).
3. **Dinh attack decouples raw sharpness, not adaptive.** Inject imbalance by random per-unit rescaling
   (function & generalization unchanged): raw sharpness correlation collapses **+0.48 → +0.23**; adaptive
   is immune (**+0.61 → +0.60**).
4. **Imbalance is the gauge coordinate.** Sweeping injected imbalance, raw-sharpness predictiveness decays
   monotonically (+0.47 → +0.18 as imbalance grows 0.66 → ~14), while adaptive stays flat at ~+0.59.

## Interpretation
The empirical success of flatness/SAM is **not** evidence that raw curvature is causal; it is evidence that
practical optimizers (SGD + weight decay) keep networks near the **balanced** representative of each gauge
orbit, where raw sharpness coincides with the invariant measure. Dinh's critique is correct but
**off-manifold**: it describes solutions no optimizer reaches. The right generalization predictor is the
gauge-invariant sharpness; *imbalance measures how gauge-inflated raw sharpness is.*

## Honest scope / prior art
Minimal linear-teacher model, one symmetry (ReLU rescaling), sharpness via random perturbation (not full
Hessian). Scale-invariant measures already exist — ASAM (Kwon 2021), relative flatness (Petzka 2021),
balancedness/BAR (Li–Zhang–He 2024), and imbalance conservation (Du 2018). The contribution is the
**unifying geometric picture** (link lives on the balanced manifold; imbalance is the gauge coordinate;
optimizers occupy it; Dinh's attack leaves it) plus a **simulable diagnostic** that makes it measurable.

## Hardening (HARDEN.md)
- **H1**: decoupling holds across widths (6, 20) and depth 3 — raw collapses under attack, adaptive immune.
- **H2**: |S_raw − S_balanced|/S_balanced tracks imbalance (log-log slope +1.06, R²=0.66) — the falsifiable bound.
- **H3**: a decoy global-norm normalization collapses like raw (+0.33→+0.09); only the scale-invariant
  (ASAM) measure survives (+0.52→+0.52) — invariance is what matters, not an incidental measure choice.

## Real-network test (REAL_NET.md, MNIST)
On 24 real MNIST classifiers (homogeneous no-bias ReLU MLP; Keskar batch-size knob), the gauge mechanism
transfers: rescaling is an exact symmetry (logit drift 1.5×10⁻⁵); a function-preserving rescaling moves raw
sharpness by a median **562%** vs adaptive **5%**; raw sharpness predicts the gap (r=+0.86) but the gauge
move erases it (r→+0.26 — Dinh reproduced on real nets); imbalance bound holds (slope +0.86, R²=0.56).
Confirms the mechanism, not a flatness–generalization law (adaptive doesn't out-predict in a
batch-confounded ensemble). GPT-style APIs can't be used — the claim needs white-box weights.

## Files
- Code: `tools/research/open_problems/flat_minima_generalization/` (flat_sim, flat_plot, flat_harden, flat_harden_plot, mnist_flat, mnist_flat_plot).
- Data: `FLAT.json`, `HARDEN.json`, `MNIST_FLAT.json`. Figures: `fig_flat.png`, `fig_flat_harden.png`, `fig_flat_mnist.png`. Notes: `SCAN.md`, `HARDEN.md`, `REAL_NET.md`.

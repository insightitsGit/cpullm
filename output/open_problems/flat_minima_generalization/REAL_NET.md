# REAL-NETWORK TEST — Discovery #10 on MNIST

**Status: UNVERIFIED_HYPOTHESIS / exploratory.** One architecture, one dataset. Confirms the gauge
*mechanism* on real nets; does not re-derive a flatness–generalization law.

## Why not a GPT-style API
Discovery #10's claim is about **loss-landscape geometry** — raw sharpness, layer imbalance ‖a‖²−b²,
the Dinh rescaling of weights. That needs **white-box weights**, which a closed chat API (gpt-4o-mini)
does not expose. The meaningful "real" test is a real deep network we own — exactly the decisive test the
paper names. (Contrast Discovery #9, whose ICL fingerprint is behavioral and *can* be read off an API.)

## What we did
Trained an ensemble of 24 real MNIST classifiers — homogeneous 2-layer ReLU MLP, **no bias**
(logits = W₂·relu(W₁x), 784→64→10), so the layer-1↔layer-2 rescaling W₁→αW₁, W₂→W₂/α leaves the **logits
exactly unchanged** (an exact symmetry even with softmax cross-entropy). Spread of generalization gaps via
the **Keskar batch-size knob** (fixed data + modest label noise; batch 16→2048 × 3 seeds). For each net we
measured raw sharpness (perturbation CE), adaptive (ASAM, |θ|-scaled) sharpness, and imbalance; then applied
the Dinh rescaling attack (logits & generalization identical) and recomputed.

## Results (MNIST_FLAT.json, fig_flat_mnist.png)
1. **The symmetry is exact on real nets** — max |Δlogit| under the rescaling attack = 1.5×10⁻⁵ (float32),
   so the function and the generalization error are untouched.
2. **Measure-level invariance (panel A).** Under one function-preserving rescaling, **raw sharpness changes
   by a median of 562%**, while **adaptive sharpness changes by 5%**. Raw sharpness is gauge-variant;
   adaptive is (numerically) gauge-invariant — on real networks.
3. **Raw sharpness predicts generalization, but the link is gauge-fragile (panel B).** Across the trained
   ensemble, raw sharpness correlates with the generalization gap at **r=+0.86** — flatness "works". But the
   Dinh rescaling, which changes nothing about the function or its generalization, **erases that correlation
   (r → +0.26±0.19)**. This reproduces Dinh's critique *on real nets*: the predictive power of raw sharpness
   is a gauge artifact.
4. **Imbalance governs the gauge inflation (panel C).** |S_raw − S_balanced| / S_balanced tracks imbalance
   with log-log slope **+0.86 (R²=0.56)** — the H2 bound holds on real networks.

## Honest scope
This confirms the **mechanism** (exact symmetry; raw gauge-variant, adaptive invariant; imbalance as the
governing coordinate; raw's generalization link is gauge-fragile) on real MNIST nets. It does **not** show
adaptive sharpness is a *better* generalization predictor here — in this batch-size-confounded ensemble the
gap is driven partly by underfitting at large batch, and adaptive does not out-predict (corr −0.26). A
dedicated study (held-out capacity controls, worst-case sharpness, larger models) would be needed for that.
One architecture (MLP, width 64), one dataset, perturbation-based sharpness. Directional evidence,
UNVERIFIED_HYPOTHESIS, not a claim about any deployed model.

## Files
- Code: `tools/research/open_problems/flat_minima_generalization/mnist_flat.py` (+ mnist_flat_plot.py).
- Data: `MNIST_FLAT.json`. Figure: `fig_flat_mnist.png`.

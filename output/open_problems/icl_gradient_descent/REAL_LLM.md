# REAL-LLM TEST — Discovery #9: a pretrained model's in-context-regression fingerprint

**Status: UNVERIFIED_HYPOTHESIS / exploratory.** One model, one task family, small dimension.
Not a claim about any specific deployed model.

## What we did
Asked a real chat model (**gpt-4o-mini**, via the agent proxy; the proxy injects the key, we send a
placeholder — no user identity sent) to do **in-context linear regression**: a prompt of (x, y) examples
with y = w·x + noise, then query points. We recovered the model's **implied weight vector** ŵ by
least-squares on its predictions and built the Discovery #9 diagnostic — the per-eigendirection
recovered-weight ratio mᵢ = ŵᵢ/wᵢ vs covariate eigenvalue λᵢ. On the **same data** we computed OLS and
ridge reference fingerprints so the model's curve is interpretable. Setup: d = 3, spectrum
λ = [4, 1, 0.25] (κ = 16), label noise σ = 0.6, 18 in-context examples, 24 queries/draw, 20 draws,
temperature 0.

## Result (ICL_LLM.json, fig_icl_llm.png)
1. **It genuinely regresses.** Prediction-vs-truth correlation **r ≈ 0.73–0.77** across runs (the model
   is only approximately deterministic at temperature 0; two runs agreed in shape).
2. **It is a REGULARIZED learner, not OLS.** Measured fingerprint (λ large→small):

   | direction λᵢ | 4.0 | 1.0 | 0.25 |
   |---|---|---|---|
   | **gpt-4o-mini** | **0.85** | **0.20** | **−0.03** |
   | OLS reference | 1.01 | 0.97 | 0.96 |
   | ridge reference | 0.80 | 0.49 | 0.17 |

   The model recovers the **high-variance** direction well (~0.85) and **under-recovers low-variance
   directions**, shrinking the smallest to ≈0 — whereas OLS recovers every direction (~1). The LLM is
   **~3.6× closer to the ridge reference than to OLS** (‖LLM−ridge‖ ≈ 0.35 vs ‖LLM−OLS‖ ≈ 1.26), and in
   fact shrinks *more aggressively* than ridge-λ=1 — consistent with a strong-ridge / finite-step-GD
   mechanism (the regularized family), not converged least squares.

## Why this matters
This is a direct, if small, empirical instance of the Discovery #9 picture: a real transformer's
in-context learning is a **regularized estimator with the ridge/GD shrinkage fingerprint**, not plain
OLS, and the per-eigendirection recovered-weight curve measured here is exactly the diagnostic the paper
proposes. It confirms the diagnostic is **runnable on a real model** and that the model lands on the
regularized (GD/ridge) side of the map — the side both ICL camps describe.

## Honest limits
- One small model, d = 3, a single Gaussian linear-regression family; ŵ recovered from noisy text
  predictions, so per-direction error bars are wide (the lowest direction straddles 0).
- The diagnostic separates **regularized (ridge/GD-family) from OLS** cleanly here; it does **not** here
  resolve GD vs ridge *within* the regularized family (that needs the cleaner anisotropic-sweep of the
  simulation, and more directions/draws than a chat model comfortably supports).
- gpt-4o-mini is not trained for numeric ICL regression; a model trained for it (or a larger model)
  would give tighter fingerprints. Directional evidence, not a definitive measurement.

## Files
- Harness: `tools/research/open_problems/icl_gradient_descent/icl_llm_test.py` (+ icl_llm_plot.py).
- Data: `ICL_LLM.json` (and `ICL_LLM_pilot.json`). Figure: `fig_icl_llm.png`.

# FINDING — Discovery #9: "ICL = gradient descent" vs "ICL = ridge/Bayes" is under-identified; a fingerprint separates them

**Status: UNVERIFIED_HYPOTHESIS.** Stylized linear-regression model; not a claim about any deployed transformer.

## The contested claim
One camp (von Oswald, Akyürek, Dai) says a transformer does in-context learning (ICL) by running
**gradient descent** in its forward pass. Another says it matches **ridge regression / Bayes-optimal**
inference (or a higher-order method). Both compare by **output matching** on Gaussian in-context linear
regression. Nobody has asked whether these mechanisms can be **told apart** from ICL behaviour.

## The model (in-context linear regression; x = log-compute irrelevant here, Σ = covariate covariance)
Each candidate learner is a linear map from the context to a weight estimate ŵ: **T-step GD** (lr η),
**preconditioned GD** (P ≈ Σ⁻¹), **ridge/Bayes** (λ_r = σ²/τ²), **OLS**. Diagnostic: the
per-eigendirection **recovered-weight ratio** mᵢ = E[ŵᵢ]/wᵢ as a function of covariate eigenvalue λᵢ.

## Two regimes (ICL.json, fig_icl.png)
1. **Isotropic covariates → under-identified.** With Σ = I every mechanism's fingerprint is a single
   flat level, so after tuning, the four learners' **test-MSE curves coincide** (n ≳ 2d, converging to
   the Bayes floor). "ICL = GD" and "ICL = ridge/Bayes" are *both* true because the predictions are the
   same — the usual experiments live here and cannot separate the mechanisms.
2. **Anisotropic covariates → identified.** With a spread spectrum (κ = 50) the fingerprints are
   **distinct closed-form shapes**, confirmed by simulation:
   - T-step GD: mᵢ = 1−(1−ηλᵢ)^T — geometric; small-λ (slow) directions lag.
   - ridge/Bayes: mᵢ = λᵢ/(λᵢ+λ_r) — shrinkage.
   - preconditioned GD (P≈Σ⁻¹): ≈ flat (this is *why* GD and ridge can look identical — Ahn et al.).
   - OLS: mᵢ = 1.

## Payoffs
- **Distinguishability is a function of conditioning.** GD-vs-best-ridge residual rises from **0.001 at
  κ = 1** (truly indistinguishable) to a ~0.12 plateau as anisotropy grows. The debate is unresolvable
  on well-conditioned data by construction; it becomes resolvable by probing ill-conditioned directions.
- **The effective number of GD steps is measurable.** Fitting 1−(1−ηλᵢ)^T to the measured fingerprint
  **recovers T** monotonically (exact for small T; an η–T trade-off adds noise at larger T).
- **Identifiability horizon T\*.** Once GD has converged on every measurable direction the fingerprint is
  flat ≈ 1 and GD is indistinguishable from OLS/ridge — so "how many GD steps" is only answerable while
  the slow directions are still moving. An honest limit, not a failure.

## Decision-relevant takeaway
Stop arguing whether ICL "is" gradient descent or ridge regression from loss curves on isotropic data —
there they are the same estimator. Probe with **anisotropic in-context covariates** and read the
per-eigendirection recovered-weight curve: its *shape* names the mechanism and its fit *recovers* the
effective step count or ridge strength. Cheap, and runnable on a real transformer's ICL outputs.

## Honest notes
- OLS and tuned mechanisms diverge near the interpolation threshold (n ≈ d); the coincidence claim is
  for n ≳ 2d, which is where the GD-vs-ridge experiments operate.
- GD stability requires η < 2/λ_max per eigendirection; violating it corrupts the largest-λ fingerprint
  (caught and fixed during prototyping).

## Real-model test (REAL_LLM.md)
Run on **gpt-4o-mini** doing in-context linear regression (d=3, 20 draws): the model genuinely regresses
(r ≈ 0.73–0.77) and its recovered-weight fingerprint is that of a **regularized learner, not OLS** —
m = [0.85, 0.20, −0.03] for λ = [4, 1, 0.25], **~3.6× closer to ridge than OLS**, under-recovering
low-variance directions. Directional confirmation that a real transformer's ICL is a regularized
(ridge/GD-family) estimator; does not resolve GD vs ridge within that family.

## Files
- Code: `tools/research/open_problems/icl_gradient_descent/` (icl_sim, icl_plot, icl_harden, icl_harden_plot, icl_llm_test, icl_llm_plot).
- Data: `ICL.json`, `HARDEN.json`, `ICL_LLM.json`. Figures: `fig_icl.png`, `fig_icl_harden.png`, `fig_icl_llm.png`.
- Notes: `SCAN.md`, `HARDEN.md`, `REAL_LLM.md`.

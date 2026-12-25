# SCAN — Discovery #9: Is in-context learning literally gradient descent?

## The contested question
- **ICL = gradient descent.** von Oswald et al. (2023) show a linear self-attention layer can implement
  a GD step on an in-context regression loss; Akyürek et al. and Dai et al. ("meta-optimizers") argue
  transformers do ICL by (preconditioned) gradient descent in the forward pass.
- **ICL = ridge / Bayes (or something else).** A large body treats optimally-tuned **ridge regression**
  (= Bayes-optimal for a Gaussian prior) as the target the transformer matches on in-context linear
  regression. Critiques (Shen et al. "Do pretrained transformers really learn ICL by GD?"; Mahankali et
  al. — "a higher-order method, not GD"; Deutch et al. — a "Layer Causality" mismatch) argue the GD
  equivalence is a synthetic-setting artifact.

Both camps compare by **output matching** on Gaussian in-context regression. A web/literature check
(Dec 2026) found no treatment of **mechanism identifiability** — whether these algorithms can even be
told apart from ICL behaviour — and notes "a clear consensus on which algorithm underlies ICL of linear
regression in full transformers has yet to emerge." It also flags that linear transformers are "not
robust to shifts in the within-context covariate distribution" — i.e. the **covariate spectrum** is the
lever.

## Engine grounding
Consistent with the documented engine audit (`../emergent_abilities/CURATED_GROUNDING.md`), the CPU-LLM
Frontier node does not generate leads on ML-methodology prose (sparse typed-edge extraction). For this
ML topic the SEARCH is grounded in the primary literature above plus a web novelty check; the sharp
question, model and analysis are the author's. The engine is not used as a lead generator here.

## The sharp, simulable question
"ICL matches GD" and "ICL matches ridge/Bayes" are both reported. Are they contradictory, or do the
predictions **coincide** in the tested regime? Is there a measurement that **separates** the mechanisms
and recovers their parameters (effective number of GD steps, ridge strength)?

## Minimal model
In-context linear regression: x ~ N(0, Σ), y = x·w + noise. Candidate in-context learners, each a linear
map ŵ = M·(context): **T-step GD** (lr η), **preconditioned GD** (P ≈ Σ⁻¹), **ridge/Bayes** (λ_r =
σ²/τ²), **OLS**. Diagnostic: the per-eigendirection **recovered-weight ratio** mᵢ = E[ŵᵢ]/wᵢ vs
eigenvalue λᵢ.

## Result (ICL.json, fig_icl.png)
- **Under-identified.** On isotropic covariates (Σ = I) the four tuned mechanisms' test-MSE curves
  **coincide** from n ≳ 2d onward, converging to the Bayes floor — loss curves cannot tell them apart.
- **Separated.** On anisotropic covariates (κ = 50) the fingerprints are **distinct**: GD mᵢ =
  1−(1−ηλᵢ)^T (geometric; slow/small-λ directions lag), ridge mᵢ = λᵢ/(λᵢ+λ_r) (shrinkage),
  preconditioned GD ≈ flat, OLS = 1. Simulation matches the closed forms.
- **Quantified.** GD-vs-best-ridge residual grows from 0.001 at κ = 1 (indistinguishable) to ~0.12 as
  anisotropy grows; the **effective GD step count T is recovered** monotonically from the fingerprint,
  up to an identifiability horizon T* (once GD converges on all measurable directions it is
  indistinguishable from OLS/ridge).

All outputs UNVERIFIED_HYPOTHESIS; stylized model, not a claim about any deployed transformer.

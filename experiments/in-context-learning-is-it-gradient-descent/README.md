# Is in-context learning literally gradient descent? A fingerprint that separates the mechanisms

**Discovery #9** — Amin Parva, Independent Researcher. Status: **UNVERIFIED_HYPOTHESIS**
(minimal linear model; **not a claim about any specific deployed transformer**).

## The question
One camp (von Oswald, Akyürek, Dai) says a transformer does in-context learning (ICL) by running
**gradient descent** in its forward pass; another says it matches **ridge regression / Bayes-optimal**
inference; critiques (Shen, Mahankali, Deutch) say the GD story is a synthetic-setting artifact. All
compare by **output matching** on in-context linear regression. Nobody has asked whether the mechanisms
can be **told apart** — the identifiability question.

## The reconciliation
On **isotropic** in-context covariates, T-step GD, preconditioned GD, ridge/Bayes and OLS are — after
tuning — the *same estimator*, so their loss curves coincide and "ICL = GD" and "ICL = ridge/Bayes" are
both "confirmed." They **diverge under an anisotropic covariate spectrum**, where the per-eigendirection
**recovered-weight ratio** mᵢ = ŵᵢ/wᵢ vs eigenvalue λᵢ is a closed-form fingerprint:

| mechanism | fingerprint mᵢ(λᵢ) |
|---|---|
| T-step GD | 1 − (1 − ηλᵢ)^T — geometric; slow (small-λ) directions lag |
| preconditioned GD (P≈Σ⁻¹) | ≈ flat — *why GD can look like ridge* |
| ridge / Bayes | λᵢ / (λᵢ + λ_r) — shrinkage |
| OLS | 1 |

**Payoffs:** GD-vs-ridge distinguishability rises from 0.001 at κ=1 (indistinguishable) to ~0.12 as
anisotropy grows; the **effective GD step count T is recovered** from the fingerprint, up to an
identifiability horizon (once GD converges on all measurable directions it is indistinguishable from
OLS/ridge). So "is ICL gradient descent?" becomes a measurement — how many effective steps, with what
preconditioner — answerable only by probing ill-conditioned directions.

## Hardening (3 stress tests, all pass)
- **H1 — finite-sample classification.** From a noisy fingerprint measured with as few as **5 probe
  contexts**, GD / preconditioned-GD / ridge are identified at **100%**. OLS is confusable (~45%) —
  the converged-limit identifiability horizon, not a failure.
- **H2 — mixtures.** A blend α·GD + (1−α)·ridge is decomposed: **α recovered on the diagonal**
  (0.0→0.08 … 1.0→1.06, bands ≤ ±0.03).
- **H3 — distribution shift.** GD↔ridge identifiability survives **Student-t** heavy tails (0.116),
  a **power-law** spectrum (0.085) and **momentum GD** (0.148, still classed as GD); isotropic
  negative control collapses to **0.003**.

## Files
- `in-context-learning-is-it-gradient-descent.pdf` / `.html` — the article (5pp, incl. §5 Hardening).
- `fig_icl.png` — main 3-panel figure; `fig_icl_harden.png` — hardening 3-panel figure.
- Code: `tools/research/open_problems/icl_gradient_descent/` (icl_sim.py, icl_plot.py, icl_harden.py, icl_harden_plot.py).
- Data: `output/open_problems/icl_gradient_descent/` — ICL.json, HARDEN.json; SCAN.md + FINDING.md + HARDEN.md alongside.

## Reproduce
```
python tools/research/open_problems/icl_gradient_descent/icl_sim.py
python tools/research/open_problems/icl_gradient_descent/icl_plot.py
```
CPU-only, < 1 min.

## Method
Question from the primary literature + a web novelty check, sharpened by a reasoning model, tested by
simulation. Consistent with the documented engine audit, the CPU-LLM engine was not used as a lead
generator for this ML topic (it grounds coverage but does not bridge results-style prose). Machine
proposes, human judges, data decide.

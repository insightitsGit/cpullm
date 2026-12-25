# HARDEN — Discovery #9: stress-testing the ICL mechanism fingerprint

**Status: UNVERIFIED_HYPOTHESIS.** Three stress tests on the per-eigendirection fingerprint diagnostic;
all pass. Minimal linear model; not a claim about any deployed transformer.

## H1 — Can you identify the mechanism from a finite, noisy fingerprint?
Measure each mechanism's fingerprint from only **m probe contexts per direction** (n = 200 examples each,
κ = 50), then classify by best-fit template.
- **GD, preconditioned-GD, and ridge classify at 100%** from as few as **m = 5** probe contexts.
- **OLS** classifies at only ~45% — because a flat-at-1 fingerprint is produced by OLS **and** by
  converged GD **and** by ridge with λ_r → 0. This is the **identifiability horizon** from the main
  finding, not a classifier failure: the diagnostic separates mechanisms that are doing something
  distinguishable; it cannot separate estimators that have collapsed to the same (OLS) limit.
- So the practically usable statement: the three non-degenerate mechanisms are perfectly identifiable
  from a tiny measurement budget; the degenerate (fully-converged) corner is provably unidentifiable.

## H2 — Does it survive a mixture (algorithm selection / blending)?
A real transformer may implement a blend, not a pure mechanism. Learner = α·GD + (1−α)·ridge; recover α
by least-squares on the GD and ridge fingerprint templates.
- **α is recovered on the diagonal** across α ∈ [0, 1]: 0.0→0.08, 0.2→0.27, 0.4→0.48, 0.5→0.57,
  0.6→0.67, 0.8→0.86, 1.0→1.06 (10–90% bands ≤ ±0.03). A small +0.07 upward bias from the non-orthogonal
  GD/ridge templates; monotone and tight. The diagnostic degrades **gracefully into a decomposition**
  rather than a brittle either/or — directly answering the "transformers aren't a pure mechanism"
  objection.

## H3 — Is the separation a Gaussian / vanilla-GD artifact?
Metric = best-fit-ridge residual on the (robust, median) measured GD fingerprint (same as main Panel C):
~0 ⇒ GD looks like ridge; > 0 ⇒ GD is identifiable as non-ridge.

| setting | GD identifiability (residual) |
|---|---|
| isotropic (negative control) | **0.003** ✓ (indistinguishable, as it must be) |
| Gaussian + geometric spectrum (baseline) | 0.115 |
| **Student-t covariates** (heavy-tailed, df=3) | **0.116** |
| **power-law spectrum** (λ_i ∝ 1/i) | 0.085 |
| **momentum GD** (heavy-ball) | 0.148 — and still **classifies as GD-family** |

The GD↔ridge separation **survives heavy-tailed covariates, a power-law spectrum, and a momentum
variant**, while the isotropic control correctly collapses to ~0. (Heavy tails occasionally destabilize
fixed-step GD on an unlucky context — a real effect — so a robust median fingerprint is used.)

## Verdict
The fingerprint diagnostic is (H1) usable from a few noisy samples for any distinguishable mechanism,
(H2) a graceful mixture-decomposer, and (H3) robust to covariate distribution, spectrum shape, and GD
variant. Its one honest limit is the convergence horizon: a fully-converged GD is indistinguishable from
OLS/ridge — by definition, not by weakness of the test.

## Files
- Code: `tools/research/open_problems/icl_gradient_descent/` (icl_harden.py, icl_harden_plot.py).
- Data: `HARDEN.json`. Figure: `fig_icl_harden.png`.

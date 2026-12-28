# HARDEN — Discovery #14 (Critical brain): stress tests

**Status: UNVERIFIED_HYPOTHESIS.** Strong confirmation, with one honest caveat.

Core claim: the scaling relation γ=(α−1)/(τ−1) + avalanche-shape collapse discriminate genuine criticality from
non-critical power-law mimics (the non-critical control the literature lacked).

## H1 — subsampling the critical process (the Priesemann concern) (ROBUST, with caveat)
Observe only a fraction p of events (binomial thinning) of the critical branching process. The size exponent τ
stays ~1.50 throughout. The scaling mismatch grows only modestly (0.13 at p=1 → 0.20 at p=0.5 → 0.27–0.29 at
p=0.1–0.05) and stays **below the 0.4 fail zone** and far below the mimic's ~1.1; the shape residual inflates
(0.049 → 0.165). So subsampling **biases the estimates but does not break the discriminator** — a subsampled
critical process remains distinguishable from a stochastic mimic. Caveat: heavy subsampling pushes the shape
residual toward the fail region, so near-complete subsampling would erode the test's power.

## H2 — mimic with IDENTICAL marginals (the decisive control) (STRONG confirm)
Bootstrap avalanche sizes and durations *independently* from the critical process's own empirical
distributions, with random profiles. This surrogate has **exactly the same exponents** (τ=1.49 vs 1.50,
α=1.79 vs 1.79) as the critical process, so no exponent-based test could tell them apart. The battery still
separates them cleanly: scaling mismatch **1.20 vs 0.13**, shape residual **0.213 vs 0.048**. Identical
marginals, destroyed size–duration coupling — caught. This is the strongest possible version of the control.

## H3 — finite-size robustness (STRONG confirm)
Recomputing the discriminator as the number of avalanches N shrinks, the critical-vs-mimic separation persists
at every N down to 5000 (critical Δγ ≈ 0.09–0.13 throughout; mimic Δγ ≈ 1.0–1.8). The test does not need huge
datasets to work.

## Verdict
The surviving, strengthened conclusion: the scaling-relation + shape-collapse battery is a **genuine
discriminator** — it catches a mimic with identical power-law exponents (H2), survives subsampling without
false-failing (H1), and holds at modest sample sizes (H3). The honest caveat is that very heavy subsampling
degrades the shape test's power, so real-data applications should report the battery *and* the observed fraction.

Files: `cb_harden.py`, `cb_harden_plot.py`, `CB_HARDEN.json`, `fig_cb_harden.png`.

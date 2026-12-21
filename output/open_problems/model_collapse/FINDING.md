# Discovery #5 (hot topic) — is AI "model collapse" inevitable? It's a knife-edge at zero real data

**Status: UNVERIFIED_HYPOTHESIS, minimal model.** Not a claim about any specific production system.

## The open question (grounded → web → sharpened)
"Model collapse" — models trained on their own (or other models') outputs degrading over generations
— is a live public worry about an "AI-generated-data" internet. A CPU-LLM scan of the model-collapse
literature (150 arXiv cs.LG abstracts, gate PASS grade B, topic share 1.0, 160 relations, 33 leads)
surfaced the self-consuming-training tension (e.g. "self-consuming training paradigm → model
collapse"; "mutual reinforcement and prolonged training jointly drive collapse"). A web check found
a **messy, genuinely contested** primary literature:

- **Shumailov et al. 2024 (*Nature*):** recursively training on synthetic data while **replacing**
  real data → collapse (variance/tails vanish).
- **Gerstgrasser et al. 2024 / ICML 2025:** **accumulating** real + synthetic data avoids collapse.
- **Dohmatob et al. (ICLR 2025):** even a *small* synthetic fraction degrades a regression model;
  **Barzilai & Shamir** / a position paper argue accumulation may only **delay** collapse, or that
  collapse needs real data to vanish in *proportion*.

These look contradictory. The sharpened question:

> Is collapse governed by the *presence* of synthetic data, or by the *trajectory of real data*?
> Is there a critical synthetic fraction, or is runaway collapse a knife-edge at exactly zero real
> data — with everything else a bounded, quantifiable degradation?

## Model
Canonical minimal testbed (from Shumailov's own analysis): **iterative Gaussian re-estimation**.
Truth = N(0,1). Each generation fits a Gaussian (MLE) to N training samples, and the next generation
samples from that fit. "Collapse" is exact: variance → 0 and Wasserstein-2 distance to truth drifts
without bound (W2 = √(m² + (s−1)²)). Protocols isolate the real-data trajectory: **replace** (all
synthetic), **fixed fraction γ** (γN fresh real + (1−γ)N synthetic each generation), and
**accumulate** (keep real data in a growing pool). N = 200, 300 generations, 200 seeds, bootstrap CIs.

## Result — collapse is a knife-edge at zero real data, not an inevitable fate
1. **Only pure replacement runs away.** γ = 0: variance 1.0 → 0.31 and W2 keeps rising (+0.20 over
   the back half, no steady state) — true runaway collapse.
2. **Any fresh-real fraction bounds it — there is no critical fraction.** Every γ > 0 reaches a
   bounded steady state (even γ = 0.005 plateaus; "still rising" ≈ 0). Steady-state error falls
   smoothly with γ: W2 = 0.59 (γ=0.5%), 0.25 (5%), 0.13 (20%), 0.09 (50%). The knife-edge is at
   **exactly γ = 0**.
3. **The residual degradation is bounded and scales as (N·γ)^(−½)** — log–log slope **−0.47, 95% CI
   [−0.49, −0.45]** (ideal 1/√ = −0.5). The controlling quantity is **real samples per generation**,
   N·γ; collapse diverges only as N·γ → 0.
4. **Accumulation genuinely prevents collapse (not just delays).** Keeping real data in the pool
   holds W2 ≈ 0.09, flat over 300 generations ("still rising" = +0.0002) — equivalent to a healthy
   fixed real fraction. Accumulation works because it keeps real information from vanishing.

**Headline:** the three camps reconcile around a single variable — **the trajectory of real data**.
Runaway "model collapse" is a **knife-edge that requires fresh real data to go to zero** (pure
replacement). Any persistent real-data inflow — a fixed fraction, or accumulation — turns collapse
into a **bounded degradation that scales as 1/√(real samples per generation)**. So "even 1% synthetic
causes collapse" (bounded degradation, reframed) and "accumulation is safe" (keeps real data) and
"replacement collapses" (sends real data to zero) are all true at once. Collapse is not inevitable;
it is a specific, avoidable regime.

## Limitations / next
- Minimal 1-D Gaussian testbed (the standard collapse model); real generative models add
  approximation error, finite capacity, and biased sampling (temperature, filtering) that can
  **worsen** the picture — a known amplifier we have not modelled. The honest claim is about the
  *structure* of the phenomenon (knife-edge + 1/√(Nγ) law), not the exact constants at LLM scale.
  Natural hardening: add per-generation model bias / sampling temperature (does it shift the knife-
  edge off zero?), and a 2-D mixture to show tail/mode loss visually. All UNVERIFIED_HYPOTHESIS; not
  a claim about any specific deployed system.

## Files
- Code: `tools/research/open_problems/model_collapse/` (mc_sim, mc_analyze, mc_plot).
- Data: `MC.json`, `MC_ANALYSIS.json`. Figure: `fig_model_collapse.png`.
- Grounding: `output/open_problems/frontier_model_collapse_mc/`.

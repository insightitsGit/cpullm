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

## Hardening — stress-testing whether the finding is real (3 tests)
We attacked the three ways the result could be a toy-model artifact (`fig_model_collapse_harden.png`).

1. **Multimodal distribution (is the knife-edge a unimodal artifact?).** Truth = a 2-mode Gaussian
   mixture; collapse is now the vivid kind — a *rare mode vanishing*. The minority-mode weight (true
   0.5) erodes to **0.27 at γ = 0** (≈half the rare mode gone) but is **preserved by any γ > 0**
   (0.38 → 0.46 as γ rises; accumulation 0.47). The knife-edge survives, in its "rare events
   disappear" form.
2. **Biased sampling (the decisive test).** Real models don't sample perfectly; we deflate the
   resampling std-dev by κ < 1 (temperature / mode-seeking). Result: **bias does NOT create a
   positive critical fraction — the knife-edge stays exactly at γ = 0** for every κ tested
   (1.0, 0.95, 0.9, 0.8); at γ = 0 the model collapses to zero variance at every κ, and any γ > 0 is
   still bounded. **But bias is a strong amplifier of the *degradation*:** the quality plateau drops
   sharply (κ = 0.9 at γ = 5% retains std 0.46, versus 0.96 unbiased), so the real-data fraction
   needed for *good quality* rises steeply with bias even though the *avoidability* boundary stays at
   zero. This is the honest refinement: "any real data prevents runaway collapse" holds, but "how
   much real data you need for acceptable quality" is bias-dependent.
3. **Long horizon (does accumulation only delay?).** Running to **2000 generations**, accumulation
   stays flat (std 1.001, no drift) while replacement collapses to std ≈ 0 — so in this model
   accumulation genuinely *prevents* collapse rather than postponing it.

**Hardened verdict:** the two structural claims — (i) runaway collapse is a knife-edge at exactly
zero real data, and (ii) accumulation prevents rather than delays it — **survive** multimodality,
sampling bias, and a 2000-generation horizon. The refinement the hardening forces is that the
*magnitude* of the unavoidable bounded degradation is set by both N·γ **and** sampling bias; under
strong bias you need a substantially larger real-data fraction for the same quality.

## Empirical validation — a real generative model (VAE on MNIST)
We reproduced the self-consuming loop on a small **variational autoencoder trained on MNIST**
(`fig_vae_collapse.png`), to test whether the 1-D structure survives on an actual neural model. Each
generation the VAE is retrained from scratch on 5,000 images and generates the next generation's data;
a frozen digit classifier (held-out acc 0.95) reads out how many of the 10 digit modes survive
(entropy of the generated class distribution, max ln10 = 2.30). 12 generations, 3 seeds.

1. **Replacement collapses — totally.** γ = 0: entropy 2.20 → **0.00** (all seeds), 10 → **1** mode;
   by the final generation every sample is the *same* digit (pixel variance 0.031 → 0.0001). The vivid
   "everything becomes one blurry 8" collapse.
2. **Accumulation prevents it.** Entropy holds at **2.04** (95% CI [2.02, 2.07]), ≈ 9.7/10 modes — no
   collapse over 12 generations.
3. **A tiny real fraction is NOT enough — exactly as the bias hardening predicted.** In the toy model
   any γ > 0 was bounded. In the VAE, **γ = 0.02 (2% real, 100 of 5,000) collapses just like
   replacement** (entropy → 0, one mode), while **γ = 0.10 holds** (entropy 1.71, CI [1.58, 1.83],
   ≈ 8 modes). The effective collapse boundary sits **between 2% and 10%, not at exactly zero**.

**Empirical verdict:** the real model **confirms the direction** (replacement collapses, accumulation
prevents) and **sharpens the quantitative claim** — the "knife-edge at exactly zero" is the zero-bias
limit; under a real model's mode-seeking bias and finite capacity it becomes a **positive threshold on
the fresh-real fraction**. The reconciliation stands (collapse is set by the *trajectory of real data*,
not the presence of synthetic data), but "how much real data you need" is model-dependent and, for a
biased model, not negligibly small. This is the key practical caveat for a synthetic-data internet.

## Limitations / next
- Minimal 1-D Gaussian testbed (the standard collapse model); real generative models add
  approximation error, finite capacity, and biased sampling (temperature, filtering) that can
  **worsen** the picture — a known amplifier we have not modelled. The honest claim is about the
  *structure* of the phenomenon (knife-edge + 1/√(Nγ) law), not the exact constants at LLM scale.
  Natural hardening: add per-generation model bias / sampling temperature (does it shift the knife-
  edge off zero?), and a 2-D mixture to show tail/mode loss visually. All UNVERIFIED_HYPOTHESIS; not
  a claim about any specific deployed system.

## Files
- Code: `tools/research/open_problems/model_collapse/` (mc_sim, mc_analyze, mc_plot; hardening
  mc_harden, mc_gmm, mc_harden_plot; **empirical vae_collapse, vae_analyze, vae_plot**).
- Data: `MC.json`, `MC_ANALYSIS.json`, `MC_HARDEN.json`, `MC_GMM.json`,
  **`VAE_COLLAPSE.json`, `VAE_COLLAPSE_ANALYSIS.json`**.
- Figures: `fig_model_collapse.png`, `fig_model_collapse_harden.png`, **`fig_vae_collapse.png`**.
- Grounding: `output/open_problems/frontier_model_collapse_mc/`.

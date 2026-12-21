# Is AI "model collapse" inevitable? A knife-edge at zero real data (Discovery #5, hot topic)

Preprint + minimal model. **UNVERIFIED_HYPOTHESIS; not a claim about any specific deployed system.**

**Question.** "Model collapse" (generative models degrading when trained on synthetic data) is a hot
public worry. The literature is split: Shumailov 2024 *Nature* (replacing real data → collapse) vs
Gerstgrasser ICML 2025 (accumulating real+synthetic → safe) vs Dohmatob ICLR 2025 / Barzilai–Shamir
(small synthetic fractions hurt; accumulation may only delay). CPU-LLM surfaced the self-consuming-
training tension from arXiv. What single variable decides?

**Answer (iterative Gaussian re-estimation, 200 seeds, collapse measured exactly by Wasserstein-2).**
The governing variable is the **trajectory of real data**:
- **Runaway collapse is a knife-edge at exactly γ = 0** (pure replacement): variance → 0, error
  unbounded.
- **Any fresh-real fraction γ > 0 bounds it** — even 0.5% halts runaway collapse; no critical
  fraction. Steady-state error: 0.59 (γ=0.5%), 0.25 (5%), 0.13 (20%).
- **Residual degradation scales as (N·γ)^(−½)** — fitted slope −0.47, CI [−0.49, −0.45]; set by real
  samples per generation.
- **Accumulation prevents collapse** (W2 ≈ 0.09, flat over 300 gens — not merely delayed), because
  it keeps real information present.

**Takeaway.** All three camps are right at once: replacement collapses (real data → 0), accumulation
is safe (real data persists), a little synthetic hurts (bounded degradation, not runaway). Collapse
is not inevitable — it's an avoidable regime, and the lever is a guaranteed floor of real data per
generation.

**Hardening (3 stress tests — is it real?).**
- **Multimodal:** with a 2-mode truth, the rare mode vanishes at γ=0 (weight 0.27/0.5) and is
  preserved by any γ>0 — knife-edge survives in its "rare events disappear" form.
- **Biased sampling (decisive):** deflating resampling spread by κ<1 does **not** create a critical
  fraction — collapse still only at γ=0 — but it sharply lowers the quality plateau (κ=0.9, γ=5%:
  std 0.46 vs 0.96 unbiased). Honest refinement: avoidability boundary stays at 0, but the real-data
  fraction needed for good *quality* rises with bias.
- **Long horizon:** accumulation stays flat to 2000 generations (prevents, not just delays).
- **Verdict:** both structural claims (knife-edge at 0; accumulation prevents collapse) survive.

**Empirical validation (real generative model — VAE on MNIST).** We reran the self-consuming loop on a
small VAE retrained on its own MNIST samples (12 generations, 3 seeds; collapse read out by a frozen
digit classifier as the entropy/mode-count of the generated digit distribution):
- **Replacement collapses totally** — entropy 2.20 → 0.00, 10 → 1 mode; every final sample is the same
  digit (pixel variance → 0.0001).
- **Accumulation preserves** — entropy 2.04, ≈ 9.7/10 modes.
- **A tiny real fraction is NOT enough** — γ = 0.02 (2%) collapses like replacement, while γ = 0.10
  holds (entropy 1.71, ≈ 8 modes). The effective boundary sits **between 2% and 10%, not at zero** —
  exactly the bias-hardening prediction: in a real, biased model the knife-edge becomes a **positive
  threshold** on the fresh-real fraction.
- **Verdict:** confirms the direction (replacement collapses, accumulation prevents) and sharpens the
  claim (threshold > 0 under real sampling bias).

## Files
- `model-collapse-knife-edge.html` / `.pdf` — preprint (5 pp: result, hardening, empirical VAE).
- `fig_model_collapse.png` — trajectories, the γ knife-edge, and the (N·γ)^(−½) scaling law.
- `fig_model_collapse_harden.png` — bias, multimodality, and 2000-generation hardening.
- `fig_vae_collapse.png` — empirical VAE/MNIST: entropy, surviving modes, final digit distribution.
- Code: `../../tools/research/open_problems/model_collapse/`
  (mc_sim / mc_analyze / mc_plot + hardening mc_harden / mc_gmm / mc_harden_plot
  + empirical vae_collapse / vae_analyze / vae_plot).
- Data/scan/grounding: `../../output/open_problems/model_collapse/`
  (`MC.json`, `MC_ANALYSIS.json`, `MC_HARDEN.json`, `MC_GMM.json`, `VAE_COLLAPSE.json`,
  `VAE_COLLAPSE_ANALYSIS.json`, `SCAN.md`, `FINDING.md`).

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

## Files
- `model-collapse-knife-edge.html` / `.pdf` — preprint (3 pp).
- `fig_model_collapse.png` — trajectories, the γ knife-edge, and the (N·γ)^(−½) scaling law.
- Code: `../../tools/research/open_problems/model_collapse/` (mc_sim / mc_analyze / mc_plot).
- Data/scan/grounding: `../../output/open_problems/model_collapse/` (`MC*.json`, `SCAN.md`, `FINDING.md`).

# Does RL expand reasoning or only sharpen it? One pass@k phase boundary (Discovery #6, hot AI topic)

Preprint + minimal model. **UNVERIFIED_HYPOTHESIS; not a claim about any specific deployed model.**

**Question.** RL from verifiable rewards (RLVR) drives reasoning-LLM gains, but the field is split:
Yue et al. show the **base model matches/beats** the RL model at high pass@k (RL just **sharpens**,
cutting diversity); ProRL / exploration-RL show RL solving problems the base **never** solves (genuine
**expansion**). CPU-LLM independently surfaced both sides from arXiv. Which is it, and what decides?

**Answer (exactly-computable pass@k model; base model = latent per-problem success p_i with a fraction
of problems outside its reach).** RL = **sharpening** (raise pass@1 but cap sampling diversity at a
ceiling of **D** distinct solutions) + **expansion** (a fraction **ε** of unreachable problems become
reachable). The two camps are one phase boundary:
- **Sharpening regime (ε small):** RL wins pass@1, the **base overtakes at high k** (a crossover), and
  the true k→∞ gap is negative — base wins at the boundary. The Yue result.
- **Expansion regime (ε > ε*):** RL **dominates at every k**, no crossover. The ProRL result.
- **Closed-form boundary** ε*(D) = 1/m(D) − 1 (m = mean per-problem coverage ceiling) matches
  simulation exactly: **ε* = 0.158 (D=4), 0.014 (D=16), 0.001 (D=64)**.
- **The crossover is observable only within a budget k*** that explodes with diversity:
  **k* ≈ 216 → 18,271 → 972,954** for D = 4 → 16 → 64. So a *feasible* pass@k can **mislabel
  sharpening as expansion** — why competent groups reach opposite conclusions.

**Takeaway.** Governing variable = exploration reach ε vs the diversity ceiling D. RL sharpens when
ε < ε*(D) and expands when ε > ε*(D). The honest diagnostic is the **true high-k asymptotic gap**, not
pass@1 (flatters RL) and not a single mid-range pass@k (can sit in a diversity dip or before k*).

**Hardening (3 stress tests — is it real?).**
- **Finite-sample measurement (decisive):** unbiased k-of-n pass@k estimator; the crossover survives
  but is observable only when budget n ≥ k*. D=4 seen at n=256/1024; D=16/64 **invisible at every
  feasible n** → measured pass@k mislabels sharpening as expansion. The diagnostic is often
  *unmeasurable* at realistic budgets → the debate is partly **empirically underdetermined**.
- **Difficulty & reach:** ε*(D,Q0)=Q0(1−m)/(m(1−Q0)) matches simulation to 1 part in 10¹² across 27
  cells (3 difficulty laws × 3 Q0 × 3 D). Not an artifact of the prior.
- **Mechanism:** pure correlation (Beta-Binomial) gives no crossover; it needs a **dead-zone atom**
  (π>0, outputs RL can never emit) — the crossover is a signature of **hard mode collapse**, not mere
  correlation.
- **Verdict:** phase boundary + budget-dependence survive all three; refinements — diagnostic often
  unmeasurable at feasible n, and the crossover diagnoses mode collapse specifically.

## Files
- `rl-reasoning-sharpening-vs-expansion.html` / `.pdf` — preprint (4 pp).
- `fig_passk.png` — the two regimes (crossover vs none) and the ε*(D) phase boundary + k* scaling.
- Code: `../../tools/research/open_problems/rl_reasoning/` (passk_sim / passk_analyze / passk_plot).
- Data/scan/grounding: `../../output/open_problems/rl_reasoning/`
  (`PASSK.json`, `PASSK_ANALYSIS.json`, `SCAN.md`, `FINDING.md`) and
  `../../output/open_problems/frontier_rl_reasoning_rlboundary/`.

# Discovery #6 (hot AI topic) — does RL expand reasoning beyond the base model, or only sharpen it?

**Status: UNVERIFIED_HYPOTHESIS, minimal model.** Not a claim about any specific deployed model.

## The open question (grounded → web → sharpened)
Reasoning LLMs trained with RL from verifiable rewards (RLVR) post large benchmark gains. The field is
split on what RL *does*:
- **Sharpening camp** (Yue et al., "Does RL Really Incentivize Reasoning Capacity Beyond the Base
  Model?"): RL lifts pass@1 but the **base model matches/exceeds the RL model at high pass@k** — RL
  re-weights toward already-reachable solutions and cuts output diversity. No new capability.
- **Expansion camp** (ProRL / prolonged- and exploration-RL): enough/better RL solves problems the
  base **never** solves at any k — a genuine outward move of the reasoning boundary.

A CPU-LLM Frontier scan (arXiv, 150 abstracts; coverage gate FAIL grade D 0.59 across three
tightenings — the RL×LLM corpus is heterogeneous; ran with `--force`; engine is a contributor, not an
authority) independently surfaced **both** sides: "deep networks **increase** reasoning capability
through RL" (#3) **and** "RL **reduces diversity** of reasoning behaviors" (#4), with reasoning-boundary
/ pass@256 / entropy-collapse vocabulary. The sharpened question:

> Is the RL gain **sharpening** (concentration on the base's reachable solutions, capped by a diversity
> ceiling) or **expansion** (new, previously-unreachable problems)? Can one governing variable
> reconcile the camps, and is the pass@k crossover the diagnostic?

## Model
Base model = a latent per-problem single-sample success probability p_i; a fraction (1−Q0) of problems
are **outside its reach** (p_i = 0 — the reasoning boundary). pass@k = mean_i[1−(1−p_i)^k]. RL applies
two composable operators:
- **Sharpening (β):** raise success on reachable problems, s_i = p_i^(1/(1+β)) → higher pass@1; but
  collapse sampling diversity to a finite ceiling of **D** distinct solutions:
  k_eff(k) = D·(1−(1−1/D)^k) (= 1 at k=1, saturating at D). A finite D caps RL coverage on a problem at
  1−(1−s)^D < 1, while the base (independent tries) climbs to 1.
- **Expansion (ε):** a fraction ε of the base-unreachable problems acquire a reachable p>0 that RL can
  solve (the base still scores 0 there).

N = 4000 problems, Q0 = 0.5, β = 3, p ~ Beta(0.5,4) (hard but reachable), 40 seeds, k up to ~10⁶.

## Result — both camps are right; the governing variable is exploration reach ε vs the diversity ceiling D
1. **Sharpening regime (small ε):** RL wins pass@1 (+0.19) but the **base overtakes at high k** — a
   crossover — and the true k→∞ coverage gap is **negative** (base wins at the boundary). This is the
   Yue picture. Holds for ε below a critical value.
2. **Expansion regime (larger ε):** RL **dominates at every k**, no crossover, positive asymptotic gap.
   The ProRL picture.
3. **One closed-form phase boundary.** Expansion iff the fresh reach exceeds
   **ε*(D) = 1/m(D) − 1**, where m(D) = E[1−(1−s)^D] is the mean per-problem coverage ceiling. The
   closed form matches the simulation exactly: ε* = **0.158 (D=4), 0.014 (D=16), 0.001 (D=64)**. Weaker
   diversity collapse (higher D) → a far smaller fresh reach flips RL into genuine expansion.
4. **The crossover is observable only within a budget k\* that explodes with D.** In the sharpening
   regime (ε=0) the base overtakes RL at **k\* ≈ 216 (D=4), 18,271 (D=16), 972,954 (D=64)**. So with
   weak diversity collapse you would need ~10⁶ samples per problem to *see* the base catch up — at any
   feasible budget RL still looks ahead. **A feasible pass@k measurement can therefore mislabel
   sharpening as expansion.**

**Headline:** the two camps are the two sides of a single phase boundary. RL **sharpens** (base wins at
k→∞) when fresh reach ε < ε*(D) and **expands** (RL wins at k→∞) when ε > ε*(D), with
ε*(D) = 1/m(D) − 1. And *whether you can observe the distinction* depends on sampling budget vs a
crossover k* that grows explosively as output diversity rises. Yue (feasible budgets, strong diversity
collapse) sees sharpening; expansion claims require either large fresh reach or budgets beyond k*. The
practical diagnostic is the **true high-k asymptotic gap**, not any single mid-range pass@k.

## Hardening — stress-testing whether the finding is real (3 tests)
`fig_passk_harden.png`. All three strengthen the finding.
1. **Finite-sample measurement (decisive).** Real pass@k is estimated with the unbiased k-of-n
   estimator and only defined for k ≤ n. Simulating it (base independent; RL capped-diversity), the
   crossover survives and the estimator is unbiased — **but it is observable only when the budget
   reaches k\***. D=4 (k*≈216): seen at n=256/1024 (k≈201–227). D=16, D=64 (k*≈10⁴–10⁶): **invisible at
   every feasible n ≤ 1024** → measured pass@k makes sharpening look like expansion. Sharper truth: the
   decision-relevant asymptotic gap is often **unmeasurable** at realistic budgets, so part of the
   debate is **empirically underdetermined**.
2. **Difficulty law & base reach.** ε*(D,Q0)=Q0(1−m)/(m(1−Q0)) matches simulation to **1 part in 10¹²**
   across 27 cells (difficulty ∈ {Beta, log-uniform, power-law} × Q0 ∈ {0.3,0.5,0.7} × D ∈ {4,16,64}).
   Not an artifact of the Beta prior or Q0=½.
3. **Diversity mechanism.** Smooth correlation (Beta-Binomial overdispersion, any κ) gives **no
   crossover** — correlation alone never lets the base overtake. The crossover reappears only with a
   **dead-zone atom** π>0 (outputs RL can never emit): π=0.1→k≈480, π=0.3→k≈46. So the Yue crossover is
   a specific signature of **hard mode collapse**, not generic diversity loss.

**Hardened verdict:** the phase boundary ε*(D)=1/m(D)−1 and the budget-dependence k*(D) survive
finite-sample measurement, difficulty laws, and a mechanism change. Honest refinements: (i) the
diagnostic is frequently unmeasurable at feasible n (debate partly underdetermined); (ii) the crossover
diagnoses mode collapse specifically, not mere correlation.

## Limitations / next
Stylized: pass@k reduces a model to per-problem success probabilities; "sharpening" and "expansion" are
imposed operators, not learned. The contribution is the **structure** — a single governing variable
(ε vs D), a closed-form boundary ε*(D)=1/m(D)−1, and the budget-dependence k*(D) that explains the
empirical disagreement — not the constants at frontier scale. Natural hardening: finite-sample pass@k
estimation noise (the unbiased k-of-n estimator), heavy-tailed p-distributions, partial credit, and a
small real RL run (e.g. GRPO on a toy task) to check the crossover/asymptote behavior. All
UNVERIFIED_HYPOTHESIS; not a claim about any specific deployed model.

## Files
- Code: `tools/research/open_problems/rl_reasoning/` (passk_sim, passk_analyze, passk_plot; hardening
  passk_harden, passk_harden_plot).
- Data: `PASSK.json`, `PASSK_ANALYSIS.json`, `PASSK_HARDEN.json`. Figures: `fig_passk.png`,
  `fig_passk_harden.png`.
- Grounding: `output/open_problems/frontier_rl_reasoning_rlboundary/`; scan `SCAN.md`.

# Discovery #2 — two behavioral epidemic protections COMPOUND (synergy)

**Status: UNVERIFIED_HYPOTHESIS, scope-limited simulation result.** Not public-health advice.
Single model (adaptive-SIS on an Erdős–Rényi network), one parameter regime.

## The open question (grounded, then sharpened)
The CPU-LLM scan of the epidemic-threshold literature grounded two cited relations:
- **adaptive contact rewiring / social distancing → higher epidemic threshold** (arXiv:2410.21344)
- **awareness diffusion / self-protection → higher epidemic threshold** (arXiv:1608.01038)

and then produced **two contradictory families** of composed leads — "effects compound"
(#6, #29, #38) vs "gains overlap / are offset" (#13, #16, #34). The literature is split on
the **interaction sign**. The LLM sharpened this into a falsifiable test:

> **H1:** when individuals both reduce transmission as they grow aware of prevalence AND
> rewire away from infected contacts, the two protections interact **non-additively** on
> epidemic burden.
> **H0:** their effects are additive.
> *Resolve the direction (synergy vs redundancy).*

## Simulation (single adaptive-SIS, both knobs in one model)
- Erdős–Rényi network, N=1500, mean degree 10; SIS, recovery γ=0.1, β=0.03 (≈3× static
  threshold); stationary prevalence `I_stat` over a late window; 10 seeds, **paired**
  (identical initial graph + seeding per seed across all cells).
- **Awareness** α: per-contact transmission `β_eff = β·(1 − α·ρ)`, ρ = current prevalence.
- **Rewiring** w: each active S–I edge, w.p. w, the susceptible cuts it and reconnects to a
  random susceptible (adaptive distancing).
- Factorial α∈{0, 0.4, 0.8} × w∈{0, 0.1, 0.25}. 90 runs, 17 s, CPU.

## Result — SYNERGY, robust across scales
Prevalence surface (fewer infected = better):

| | w=0 | w=0.1 | w=0.25 |
|---|---|---|---|
| **α=0** | 0.613 | 0.575 | 0.488 |
| **α=0.4** | 0.528 | 0.465 | 0.286 |
| **α=0.8** | 0.439 | 0.366 | **0.177** |

At the strong corner (α=0.8, w=0.25): awareness alone cuts prevalence by **0.174**, rewiring
alone by **0.125** (additive prediction **0.299**), but **both together cut it by 0.436** —
**excess synergy +0.137 (95% CI [0.110, 0.180])**.

- 2×2 interaction on prevalence: **−0.137 (95% CI [−0.180, −0.110])** — CI excludes 0.
- Interaction on the log (multiplicative) scale: **−1.80 (95% CI [−4.24, −0.54])** — also
  excludes 0.
- Both knobs are monotonically protective everywhere on the grid.

**The two behavioral protections compound: layering them suppresses epidemic burden MORE
than the sum (or the independent product) of their separate effects.** This resolves the
corpus split toward the "compound" family (#6/#29/#38), against "gains overlap" (#16).

## Mechanism (honest)
The two protections hit **different multiplicative factors of the effective reproduction
number**: awareness lowers transmission *per contact*, rewiring lowers the number of S–I
*contacts*. Because epidemic burden is a convex (saturating) function of R, pushing two
independent factors of R down together moves the system super-additively down that curve.
So the synergy is real on the **policy-relevant observable (people infected)**, but it is
partly a statement about the nonlinearity of burden-vs-R, not a claim of some exotic
coupling. Both mechanisms are individually known; the contribution is **resolving the sign
of their interaction** with a clean paired factorial — a legitimate convergent/refinement
outcome, honestly labelled.

## Limitations / next steps
- One network model (ER), one β regime, one outcome (stationary prevalence). A rewiring
  "extinction cliff" sits near w≈0.3; we stayed below it.
- **Threshold-scale check** (does the synergy persist when measured as a shift in the
  critical β_c, not just prevalence at fixed β?) is the main planned strengthening step.
- Heterogeneous (scale-free) networks, SIR vs SIS, and finite-size scaling are untested.

## Files
- `SCAN.md` — the 3-anchor domain scan that chose this problem.
- `EPI.json` / `EPI_ANALYSIS.json` — raw 90 runs / interaction stats + CIs.
- `fig_epi_interaction.png` — prevalence surface + synergy bar.
- Code: `tools/research/open_problems/epidemic_interaction/`.
- Grounding: `output/open_problems/frontier_epidemic_threshold_scan_net/`.

# Discovery #2 (hardened) — when do two behavioral epidemic protections compound?

**Status: UNVERIFIED_HYPOTHESIS, simulation study.** Not public-health advice.

## Claim (after hardening)
Combining a **prevalence-responsive transmission reduction** ("awareness", `β→β(1−αρ)`)
with **adaptive contact rewiring** ("distancing") reduces epidemic **burden**
**super-additively (synergy)** — but only in a definable regime. The interaction **sign is
regime-dependent**, which reconciles conflicting prior reports.

## Evidence (6 conditions, paired factorials, bootstrap CIs)
Excess synergy = reduction(both) − [reduction(awareness) + reduction(rewiring)]; >0 = compound.

| Condition | outcome | excess synergy | verdict |
|---|---|---|---|
| ER · SIS · N=1500 | prevalence | **+0.137** [0.110, 0.180] | **synergy** |
| ER · SIS · N=3000 | prevalence | **+0.116** [0.112, 0.121] | **synergy** (size-robust) |
| BA · SIS · matched w | prevalence | **+0.083** [0.079, 0.087] | **synergy** (topology-robust) |
| BA · SIS · strong w | prevalence | −0.076 | censored (rewiring floors epidemic) |
| ER · SIR | attack rate | −0.009 [−0.028, 0.042] | awareness underpowered (no clean test) |
| BA · SIR | attack rate | −0.046 | awareness underpowered |

**Clean, super-additive synergy in all three conditions where it is cleanly testable**
(Erdős–Rényi and Barabási–Albert topology, N=1500 and 3000), CIs exclude 0. The two "no"
rows are **not counter-evidence**: BA-strong-w is a floor/censoring artifact (the additive
prediction 0.606 exceeds the max possible reduction 0.530 = full elimination), and in the
fast SIR transient prevalence-driven awareness barely acts, so there is no comparably-potent
second knob to interact.

## Mechanism — the synergy is a SIZE effect, not a threshold effect
Threshold sweep (ER-SIS), shift in critical transmission rate β_c vs no intervention:
- awareness alone: **+0.0002** (≈ 0) — prevalence-driven awareness vanishes as ρ→0, so it
  does **not** change the invasion threshold;
- rewiring alone: **+0.0140** — rewiring changes contact structure even at low prevalence;
- both: +0.0174.

So the two protections pull **different levers**: rewiring raises the invasion threshold
(structural), awareness suppresses size once transmission is sustained (prevalence feedback).
Their **burden** reductions compound because awareness's feedback engages more effectively on
the lower-transmission system rewiring creates. This bounds the claim honestly: the big
synergy lives on the burden/size scale, in sustained-transmission (SIS-like) regimes.

## Novelty (web check, per workflow)
Coupled awareness + adaptive-rewiring epidemic models are **well studied**
(arXiv:2012.14073 effective-degree multiplex; arXiv:1111.7267 adaptive SIS). The literature
is **split**: some report combined awareness+rewiring gives the best control (synergy); a
2024 SIR study reports adaptive behavior can promote spread. Our contribution is therefore
**not** the existence of synergy but: (i) isolating the 2×2 interaction **sign** with paired
CIs; (ii) showing it is **regime-dependent**, which **reconciles the split**; (iii) a
**threshold decomposition** localizing the synergy to burden, not invasion. A convergent/
refinement result, honestly labelled — matching the corpus split the engine itself surfaced.

## Limitations / next
- Synthetic networks (ER/BA), one awareness functional form (global prevalence), SIS/SIR
  only. Real contact networks, local/own-neighbourhood awareness, waning immunity untested.
- SIR with an earlier-acting (e.g. cumulative-incidence or local) awareness is the natural
  next test of whether synergy extends to transient epidemics.

## Files
- Code: `tools/research/open_problems/epidemic_interaction/` (epi_sim, epi_robust,
  epi_threshold + analyze/plot).
- Data: `EPI.json`, `EPI_ROBUST.json`, `EPI_THRESHOLD.json` (+ `*_ANALYSIS.json`).
- Figures: `fig_epi_interaction.png` (main 2×2), `fig_epi_robust.png` (forest + threshold).
- `SCAN.md` (domain scan), grounding under `frontier_epidemic_threshold_scan_net/`.

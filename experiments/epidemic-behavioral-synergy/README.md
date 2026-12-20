# When two behavioral epidemic protections compound (Discovery #2)

Preprint + simulation study. **UNVERIFIED_HYPOTHESIS; not public-health advice.**

**Question.** Awareness (prevalence-driven transmission reduction) and adaptive rewiring
(distancing) each raise the epidemic threshold. Do they *compound*, *add*, or *saturate*
when used together? The CPU-LLM evidence engine surfaced both relations with citations —
and surfaced a contradiction between "compound" and "overlap/offset" leads, mirroring a
genuine split in the published literature.

**Answer (resolved by factorial simulation).** On the burden scale the two protections are
**super-additive (synergy)** — robust across Erdős–Rényi and Barabási–Albert topology and
system size (N=1500, 3000) — but the synergy is **regime-dependent**: it vanishes when one
protection floors the epidemic, and in fast SIR transients where prevalence-driven awareness
cannot engage. A threshold sweep shows awareness does **not** move the invasion threshold
β_c while rewiring does, so the synergy is a **size effect**, not a threshold effect.

| | |
|---|---|
| Main synergy (ER-SIS, strong corner) | +0.137 excess, 95% CI [0.110, 0.180] |
| Size-robust (N=3000) | +0.116 [0.112, 0.121] |
| Topology-robust (BA, matched w) | +0.083 [0.079, 0.087] |
| Threshold shift: awareness / rewiring | +0.0002 / +0.014 |

**Contribution (honest).** Both mechanisms are individually known; the split on their
interaction is reconciled here by (i) isolating the 2×2 interaction sign with paired CIs,
(ii) showing regime-dependence, (iii) localizing the synergy to burden via the threshold
test. A convergent/refinement result.

## Files
- `epidemic-behavioral-synergy.html` / `Epidemic-behavioral-synergy.pdf` — the preprint (4 pp).
- `fig_epi_interaction.png`, `fig_epi_robust.png` — figures.
- Code: `../../tools/research/open_problems/epidemic_interaction/`.
- Data/analysis/scan: `../../output/open_problems/epidemic_interaction/`.

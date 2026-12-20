# Is "collateral-sensitivity cycling" about collateral sensitivity? (Discovery #3)

Preprint + minimal evolutionary model. **UNVERIFIED_HYPOTHESIS; not clinical advice.**

**Question.** Collateral sensitivity (CS) — resistance to drug A raising sensitivity to drug B —
is proposed as a basis for drug-cycling schedules. The literature is split: CS value is
"contingent on repeatability" (Nichol 2019) yet "cycling helps independently of CS, modestly"
(Roemhild 2022). The CPU-LLM engine surfaced the same tension from PubMed. When does CS-cycling
beat the alternatives, and *why*?

**Answer (minimal stochastic 4-genotype model).** Monotherapy never cures (resistance rescues).
CS-informed cycling beats random cycling, but the advantage **decomposes**:
- **Resistance steering (CS-independent): +0.14 cure prob [0.085, 0.20]** — switching off the drug
  the dominant clone resists. Real and robust.
- **Collateral-sensitivity specific: +0.04 [−0.03, +0.11]** — includes zero, and does **not grow**
  with collateral-kill strength (switching already eliminates the dominant clone → redundant).
- **Escape evolution** (generalist resistance) erodes all strategies above a threshold rate.

**Takeaway.** Most of the benefit credited to "CS cycling" is actually CS-agnostic resistance
steering; this reconciles the split literature and *explains* why the empirical CS effect is
modest. Testable reframing: resistance-steered switching should nearly match CS-optimised
schedules in multi-drug in-vitro evolution.

## Files
- `collateral-sensitivity-cycling.html` / `.pdf` — preprint (3 pp).
- `fig_cs_cycling.png` — escape erosion + steering/CS decomposition.
- Code: `../../tools/research/open_problems/amr_collateral_sensitivity/`.
- Data/scan/grounding: `../../output/open_problems/amr_collateral_sensitivity/`.

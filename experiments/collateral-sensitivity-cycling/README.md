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

**Hardening (2–4 drugs × cross-resistance χ).** The boundary where CS stops being redundant:
- **Drug-specific resistance (χ = 0): CS redundant for every drug count** — the 2-drug null
  *generalizes* to 3 and 4 drugs; any non-resisted switch clears the clone.
- **Cross-resistance + ≥3 drugs: CS becomes valuable** — CS-informed − steering grows to
  **+0.10 [0.06, 0.15]** (D=3, χ=0.6) and **+0.17 [0.12, 0.23]** (D=4, χ=0.6), CIs exclude 0.
- **With 2 drugs the gap is exactly 0 at every χ** (steering and CS pick the same drug).
- **Both conditions are required**; neither alone suffices. Mechanism: under cross-resistance a
  random non-resisted drug is itself partially resisted, so only the collaterally-sensitive drug
  reliably kills — CS supplies information steering lacks.

## Files
- `collateral-sensitivity-cycling.html` / `.pdf` — preprint (4 pp, incl. hardening section).
- `fig_cs_cycling.png` — escape erosion + steering/CS decomposition.
- `fig_cs_multidrug.png` — the 2–4 drug × cross-resistance boundary (hardening).
- Code: `../../tools/research/open_problems/amr_collateral_sensitivity/`
  (`cs_sim`/`cs_analyze`/`cs_plot` + hardening `cs_multidrug`/`cs_multidrug_analyze`/`cs_multidrug_plot`).
- Data/scan/grounding: `../../output/open_problems/amr_collateral_sensitivity/`
  (`CS*.json`, `CS_MULTIDRUG*.json`).

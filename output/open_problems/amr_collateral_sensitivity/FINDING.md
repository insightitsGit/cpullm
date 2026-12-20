# Discovery #3 — is "collateral-sensitivity cycling" really about collateral sensitivity?

**Status: UNVERIFIED_HYPOTHESIS, minimal evolutionary model.** Not clinical advice.

## The open question (grounded → web → sharpened)
A CPU-LLM scan of the collateral-sensitivity (CS) literature (100 PubMed abstracts, gate PASS,
150 relations, 29 leads) surfaced a tension: CS "affects cycling protocols" (leads #20/#23/#25/
#27/#28) but "the increase in CS … may be offset by adaptive solutions" (#17/#18/#10). A web
check confirmed the field is split and qualitative: CS value is "contingent on the repeatability
of evolution" (Nichol 2019), yet "cycling affects resistance evolution independently of CS" with
a "modest" effect (Roemhild 2022). Sharpened question:

> How reliable must CS be (repeatability p per lineage) for CS-informed drug cycling to beat
> random cycling / monotherapy, and how much does escape evolution (generalist resistance)
> erode that advantage?

## Model
Minimal stochastic 4-genotype evolutionary model (S, Ra, Rb, Rab), carrying capacity, resistance
cost, drug killing (+ collateral extra-kill when CS is "realized", prob p), mutation
S→Ra/Rb and Ra/Rb→Rab (escape, rate μ), Poisson demographic noise (→ stochastic cure).
Protocols: monotherapy, random cycling (CS-agnostic), CS-informed cycling (switch to the drug
the dominant resistant clone is collaterally sensitive to). Outcome = cure probability over 400
seeds. Phase grid: p ∈ {0…1} × μ_esc ∈ {1e-7…1e-4}.

## Result — the mechanism credited isn't doing most of the work
1. **Monotherapy never cures** (0% across all cells) — resistance rescues the population.
2. **CS-informed cycling beats random cycling**, and the advantage **decomposes**:
   - **Resistance steering (CS-independent): +0.14 cure probability, 95% CI [0.085, 0.20]** —
     the gain at p=0, where CS cannot be realized. This is just *switching off the drug the
     dominant clone resists*. Robustly positive.
   - **CS-specific (needs repeatability): +0.04, 95% CI [−0.03, +0.11]** — the extra gain from
     CS being repeatable. **Overlaps zero**; cure rises with p only weakly (slope +0.04).
3. **The CS-specific part is ~+0.04 regardless of how strong the collateral kill is** (collateral
   extra-kill 1.5 → 8.0 all give +0.04–0.05). Because switching to the non-resisted drug already
   eliminates the dominant clone, the collateral extra-kill is **largely redundant with the act
   of switching**.
4. **Escape evolution erodes everything**: max achievable cure falls from 0.78 (μ=1e-7) to 0.00
   (μ≥1e-5). Above a threshold escape rate, generalist resistance "offsets" CS entirely — exactly
   the grounded engine lead (#17/#18).

**Headline:** in this model, almost all the benefit attributed to "collateral-sensitivity
cycling" is actually **CS-agnostic resistance steering**; the collateral-sensitivity mechanism
itself adds little and does not scale with collateral-kill strength. This reconciles the split —
Roemhild (cycling helps independently of CS; effect modest) and Nichol (CS value needs
repeatability) — and *explains why* the empirical CS effect is modest: the switching does the work.

## Limitations / next
- Minimal model: two drugs, one escape route, symmetric CS, synthetic parameters. More drugs,
  asymmetric/partial CS, dose structure, and multi-step resistance are untested and could change
  the steering/CS balance. A 3+ drug setting (where steering has more choices) is the natural next
  test. All UNVERIFIED_HYPOTHESIS; not clinical guidance.

## Files
- Code: `tools/research/open_problems/amr_collateral_sensitivity/` (cs_sim, cs_analyze, cs_plot).
- Data: `CS.json`, `CS_ANALYSIS.json`. Figure: `fig_cs_cycling.png`.
- Grounding: `output/open_problems/frontier_collateral_sensitivity_scan_cs2/`.

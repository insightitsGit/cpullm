# What stabilizes a metacommunity: patch count, not connectivity (Discovery #4)

Preprint + minimal ecological model. **UNVERIFIED_HYPOTHESIS; not ecological-management advice.**

**Question.** Does metacommunity stability depend on *how* patches are connected (dispersal rate,
network topology) or on *how many* asynchronous patches there are? Live 2024 split: classic
spatial-insurance theory (connectivity matters, hump-shaped in dispersal) vs Suzuki & Economo 2024
*Am. Nat.* and a *PNAS* 25-yr grassland study (stability insensitive to connectivity; patch number
matters). CPU-LLM surfaced the same "mechanism supports stability but is cancelled by a stressor"
tension from PubMed.

**Answer (minimal stochastic Ricker metapopulation, 200 seeds/cell).** The debate is a scale
confusion:
- **Dispersal stabilizes LOCALLY** (single-patch invariability +2.6, CI [2.61, 2.62] from d=0→0.5)
  — the classic effect.
- **Regional (whole-metacommunity) stability is ~insensitive to dispersal AND topology** (all cells
  within CV 0.7%; paired dispersal effect −0.05).
- **Regional stability is a √M portfolio** in the number of patches (log-log slope 0.499,
  CI [0.498, 0.501]; ideal averaging = 0.5).
- **The portfolio runs on asynchrony:** environmental correlation collapses regional stability
  (10.1 → 2.7 as ρ: 0 → 0.9), independent of dispersal.
- Robust to dispersal mortality (c = 0.2, 0.5) — not a biomass-conservation artifact.

**Takeaway.** Dispersal stabilizes patches; whole-metacommunity stability is a √(number of
asynchronous patches) portfolio that connectivity barely moves. Both camps are right at different
scales. Reframing: to stabilize a region, protect/multiply independently fluctuating patches, not
rewire corridors — which also explains the empirical connectivity null.

## Files
- `metacommunity-portfolio-vs-connectivity.html` / `.pdf` — preprint (3 pp).
- `fig_metacommunity.png` — dispersal (local vs regional), √M portfolio, correlation collapse.
- Code: `../../tools/research/open_problems/metacommunity_stability/` (meta_sim / meta_analyze / meta_plot).
- Data/scan/grounding: `../../output/open_problems/metacommunity_stability/`
  (`META*.json`, `SCAN.md`, `FINDING.md`).

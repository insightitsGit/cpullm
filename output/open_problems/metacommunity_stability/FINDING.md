# Discovery #4 — what actually stabilizes a metacommunity: the number of patches, not how they're wired

**Status: UNVERIFIED_HYPOTHESIS, minimal model.** Not ecological-management advice.

## The open question (grounded → web → sharpened)
A CPU-LLM scan of the biodiversity/ecosystem-stability literature (150 PubMed abstracts, gate PASS,
grade B, 297 relations, 39 leads) kept surfacing one shape of tension: a spatial mechanism
*supports* ecosystem stability but that support "may be cancelled" by a stressor (leads #15/#22/
#36/#37: spatial heterogeneity / microbiome restructuring / spatial structure give stability,
"cancelled by land-use intensification / human land conversion"), and several "jointly drive
stability … effects may compound" leads (#20/#23). A web check mapped this onto a **live, current
disagreement**:

- **Classic spatial-insurance theory** (Mouquet & Loreau): dispersal connectivity matters;
  metacommunity stability is hump-shaped in dispersal (intermediate dispersal is critical).
- **Suzuki & Economo 2024 (*Am. Nat.*)** + a **2024 *PNAS* 25-yr grassland study**: metacommunity-
  scale stability is **largely insensitive to connectivity / network topology**; the **number of
  patches** is what matters.

> Sharpened question: is metacommunity stability governed by *how patches are connected*
> (dispersal rate, network topology) or by *how many* asynchronous patches there are — and does the
> answer depend on spatial scale (local vs regional) and on environmental correlation?

## Model
Minimal stochastic **Ricker metapopulation** on M patches, coupled by dispersal of rate d over a
network (complete / ring / star / random), driven by temporally-white, spatially-correlated (ρ)
environmental noise. Stability = **invariability** (temporal mean / SD). Two scales: **local**
(mean over patches of per-patch invariability) and **regional** (invariability of summed biomass).
200 seeds/cell, paired across dispersal within a topology; bootstrap CIs.

## Result — the debate dissolves once you separate scale from connectivity
1. **Regional stability is nearly insensitive to connectivity.** Across every dispersal rate
   (d = 0 → 0.5) *and* all four topologies, regional invariability sits at 9.95–10.30 — a spread of
   **CV = 0.7%**. The paired dispersal effect (d = 0 → 0.5, complete) is **−0.05, 95% CI
   [−0.07, −0.04]** — statistically nonzero but negligible. → reproduces Suzuki & Economo.
2. **Dispersal's stabilizing effect is real but purely LOCAL.** Local invariability rises
   **+2.62, 95% CI [2.61, 2.62]** from d = 0 to 0.5 (a >2× increase; CV across connectivity 22.9%).
   → reproduces the classic spatial-insurance intuition — at the *local* scale, which is why both
   camps had evidence.
3. **Regional stability is a textbook √M portfolio in patch count.** Regional invariability scales
   as M^β with **β = 0.499, 95% CI [0.498, 0.501]** (ideal statistical averaging is 0.5); local
   invariability is flat in M. The real lever is the **number of asynchronous patches**, not the
   wiring.
4. **The portfolio runs on asynchrony.** Raising environmental correlation collapses regional
   stability (ρ = 0 → 0.9 at d = 0.05: **10.06 → 2.67**), independent of dispersal. When patches
   fluctuate together, adding or rewiring them buys almost nothing.

**Headline:** the dispersal-connectivity debate is a scale confusion. **Dispersal stabilizes
local patches; it is nearly irrelevant to whole-metacommunity stability, which is a √(number of
asynchronous patches) portfolio.** Both camps are right about different scales; the regional driver
neither camp's framing centers is simply *how many independently-fluctuating patches exist*. This
also explains the empirical null (grassland study): connectivity manipulations can't move a
quantity set by patch count and asynchrony.

## Robustness
- **Not a biomass-conservation artifact:** repeating Experiment A with dispersal **mortality**
  (cost c = 0.2 and 0.5, which breaks the exact conservation of total biomass under dispersal) left
  regional invariability flat in d (if anything slightly rising: 9.99 → 10.42 at c = 0.2; → 10.89 at
  c = 0.5) while local still rose (2.51 → 4.74). The regional insensitivity to dispersal is real.
- Topology-invariance holds for complete/ring/star/random alike (part of the CV = 0.7% above).

## Hardening — the rescue effect bounds the headline (and both camps map to regimes)
The sharpest objection: the base model has no *true* local extinction, so dispersal's **rescue
effect** — the classic reason connectivity should matter regionally — cannot operate. We added a
hard extinction threshold (a patch below θ = 1 dies and can only be recolonized by immigration) and
**disturbance events** that crash patches at frequency p, then re-ran dispersal × disturbance and a
topology sweep (200 seeds; `fig_metacommunity_rescue.png`).

1. **Without local extinction the headline holds** (p = 0: persistence ≡ 1, regional stability flat
   in dispersal and topology, as above).
2. **With local extinction, connectivity becomes a survival threshold.** There is a critical
   dispersal rate below which the whole (closed) metacommunity goes regionally extinct and above
   which the rescue effect sustains it — and that threshold **rises with disturbance**: d\* ≈ 0.01
   at p = 0.02, d\* ≈ 0.02 at p = 0.1 (below d\*, persistence 0.0–0.3; above, persistence = 1 and
   regional invariability ≈ 6–8). Connectivity flips from irrelevant to decisive.
3. **Topology also becomes decisive under disturbance.** At p = 0.1, meshed networks (complete,
   ring, random) all rescue fully by d ≈ 0.05, but the **star** (hub-and-spoke) collapses to 0
   occupancy at d = 0.05 and reaches only 0.85 even at d = 0.2 — the hub is a single point of
   failure for recolonization. In the benign regime all four topologies were identical.

**Hardened headline:** the "connectivity doesn't matter" result is **bounded to the persistence-safe
regime**. The √M portfolio and connectivity-insensitivity govern stability *as long as patches do
not truly go extinct*; once disturbance drives local extinctions, the **rescue effect** makes both
dispersal rate (a threshold rising with disturbance) and network topology (hub-fragility) decisive.
This cleanly reconciles the field **by regime**: Suzuki & Economo / the grassland null describe the
persistence-safe regime; classic spatial-insurance / connectivity concerns describe the
extinction-prone regime.

## Limitations / next
- Minimal model: single guild (no explicit interspecific competition matrix or trophic structure),
  one noise structure, invariability as the only stability metric, closed region. Multi-species
  Lotka-Volterra, source–sink heterogeneity, and extinction/colonization (where the *rescue effect*
  could make dispersal matter regionally) are untested and are the natural next step. All
  UNVERIFIED_HYPOTHESIS; not ecological-management advice.

## Files
- Code: `tools/research/open_problems/metacommunity_stability/` (meta_sim, meta_analyze, meta_plot).
- Data: `META.json`, `META_ANALYSIS.json`. Figure: `fig_metacommunity.png`.
- Grounding: `output/open_problems/frontier_diversity_stability_divstab/`.

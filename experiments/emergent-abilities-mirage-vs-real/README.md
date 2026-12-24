# Emergent abilities: real, or a metric mirage? A positive test

**Discovery #8** — Amin Parva, Independent Researcher. Status: **UNVERIFIED_HYPOTHESIS**
(minimal model; **not a claim about any specific deployed model**).

## The question
Wei et al. report LLM capabilities that *emerge* as sharp, unpredictable jumps at scale. Schaeffer
et al. (*"Are Emergent Abilities of LLMs a Mirage?"*, NeurIPS 2023 best paper) show the jumps largely
vanish under a smooth metric — "emergence" is an artifact of discontinuous metrics (exact-match). The
field argues mirage-vs-real; nobody has a *positive* test that measures how much of an observed
emergence is metric versus a genuine change in capability.

## The reconciliation
An "emergent jump" is **under-identified**: a smooth capability `p(x)` seen through exact-match over
`k` steps (accuracy `p(x)^k`) and a genuine near-discontinuous transition `p_true(x)` both jump. Two
cheap measurements separate them:

1. **Threshold shift with task length `k`.** Mirage: apparent threshold `x_k = x0 + w·logit(0.5^{1/k})
   ≈ x0 + w·ln k` — shifts to larger scale as the task lengthens (6.3× more shift than a genuine
   transition over k=1→80). Genuine: `x_k` is **k-invariant**. The shift magnitude ∝ underlying width,
   so it *measures* how broad the real capability change is.
2. **Smooth-metric sharpness.** Mirage flattens (0.25); genuine transition stays sharp (1.67, 6.7×) —
   it survives the metric change.

*Does the apparent threshold move with task length, and does the jump survive a smooth metric?*
Mirage → moves / doesn't survive. Real → fixed / survives.

**Honest correction** (caught by the sim): exact-match *max-slope* in log-compute **saturates** with
`k` (~`0.5·ln2/w`), it does not grow — emergence under exact-match is not an unbounded discontinuity;
it only looks abrupt because accuracy is pinned near a zero floor and the threshold shifts late.

## Files
- `emergent-abilities-mirage-vs-real.pdf` / `.html` — the article (4pp).
- `fig_emergence.png` — 3-panel figure.
- Code: `tools/research/open_problems/emergent_abilities/` (emergence_sim.py, emergence_plot.py).
- Data: `output/open_problems/emergent_abilities/EMERGENCE.json`; scan + finding in the same folder.
- Grounding: `output/open_problems/frontier_emergent_abilities_mirage/` (gate failed, Frontier
  returned 0 — question taken from the primary literature; engine grounded the terrain only).

## Reproduce
```
python tools/research/open_problems/emergent_abilities/emergence_sim.py
python tools/research/open_problems/emergent_abilities/emergence_plot.py
```
CPU-only, < 1 min.

## Method
Hypothesis grounded (here, weakly) by an evidence engine, sharpened by a reasoning model, tested by
simulation. Machine proposes and grounds; human judges; data decide. The engine is a contributor, not
the final authority.

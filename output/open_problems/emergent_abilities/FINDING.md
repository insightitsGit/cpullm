# FINDING — Discovery #8: an "emergent" jump is under-identified; two measurements separate mirage from real

**Status: UNVERIFIED_HYPOTHESIS.** Stylized model; not a claim about any specific deployed model.

## The contested claim
Wei et al.: capabilities emerge as sharp, unpredictable jumps at scale. Schaeffer et al. (NeurIPS-23
best paper): the jumps are a **mirage** of discontinuous metrics (exact-match) — a smooth model looks
emergent under exact-match, gradual under a smooth metric. The field argues mirage-vs-real; nobody has
a *positive* test that, given an emergence curve, says how much is metric and how much is capability.

## The model (capability × metric nonlinearity; x = log-compute)
- Smooth per-step capability p(x) = σ((x−x0)/w). Task needs **k** steps; **exact-match** = p(x)^k;
  **smooth metric** = p(x). A **genuine transition** has near-discontinuous p_true (width w_true ≪ w).
- Both a smooth capability under exact-match and a genuine transition produce a "jump," so the jump
  alone is under-identified.

## Two diagnostics (EMERGENCE.json, fig_emergence.png)
1. **Apparent-threshold shift with task length k.** Smooth capability: x_k = x0 + w·logit(0.5^(1/k))
   ≈ x0 + w·ln k — the apparent emergence point **shifts to larger scale as k grows** (6.3× more shift
   than a genuine transition over k=1→80: 4.5 vs 0.71). Closed form = simulation. A genuine transition
   is **k-invariant**. The shift magnitude ∝ the underlying transition width, so it *measures* how
   broad the real capability change is.
2. **Smooth-metric sharpness.** Mirage flattens to max-slope 0.25; a genuine transition stays sharp at
   1.67 (**6.7×**). "Does the jump survive a smooth metric?" — mirage: no; real: yes.

Together: *(i) does the apparent threshold move with task length, and (ii) does the jump survive a
smooth metric?* Mirage → moves / does-not-survive. Real → fixed / survives. This is a positive
classifier, and the threshold shift quantifies the metric-vs-capability split.

## Honest correction surfaced while prototyping
A first guess ("exact-match sharpness grows ∝ k") was **wrong** and the simulation caught it:
exact-match max-slope in log-compute **saturates** at ≈ 0.5·ln2/w, independent of k. Emergence under
exact-match is not an unbounded discontinuity — it only *looks* abrupt because accuracy is held near a
zero floor (p^k is tiny until p≈1) and the apparent threshold shifts late. The real, k-dependent
signature is the **threshold location**, not the slope.

## Decision-relevant takeaway
Don't debate whether a capability "emerged." Measure two things on the scaling data: whether the
apparent threshold moves as you lengthen the task, and whether the jump persists under a smooth metric.
Those place an observed emergence between "metric mirage" and "genuine phase transition," and the
threshold shift tells you how much of each. Cheap to run on existing scaling suites.

## Files
- Code: `tools/research/open_problems/emergent_abilities/` (emergence_sim, emergence_plot).
- Data: `EMERGENCE.json`. Figure: `fig_emergence.png`.
- Grounding: `output/open_problems/frontier_emergent_abilities_mirage/`; scan `SCAN.md`
  (gate failed, Frontier empty — question from primary literature).

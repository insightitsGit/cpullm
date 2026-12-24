# SCAN — Discovery #8: Emergent abilities — real, or a metric mirage?

## The contested question
- **Wei et al., "Emergent Abilities of Large Language Models"** (TMLR 2022): certain capabilities
  are *absent* in smaller models and *appear* abruptly past a scale threshold — sharp, unpredictable
  "emergence."
- **Schaeffer et al., "Are Emergent Abilities of Large Language Models a Mirage?"** (NeurIPS 2023,
  best paper): the jumps are largely an artifact of **discontinuous / nonlinear metrics** (exact-match,
  multiple-choice grading). A smoothly-improving model looks emergent under exact-match but gradual
  under a smooth, continuous metric; emergence "mostly disappears" when you change the metric.

The field treats this as mirage-vs-real. What is missing is a **positive test**: given an observed
emergence curve, decide how much is metric artifact and how much is a genuine change in the model's
capability — and *measure* it.

## Engine grounding (CPU-LLM Frontier)
- Corpus: 150 arXiv abstracts; query tightened to "emergent abilities language models sharp
  unpredictable exact-match metric mirage scaling capability".
- Coverage gate **FAILED** (grade D, topic-document-share 0.30, 129 relation edges) across two query
  variants; the arXiv corpus for "emergent abilities" is topically scattered (scaling laws,
  in-context learning, grokking, mechanistic interpretability). Ran with `--force`; Frontier returned
  **0 UNVERIFIED_HYPOTHESIS entries**. So for this topic the engine confirmed the terrain but surfaced
  **no lead**; the sharp contested question is taken entirely from the primary literature above, and
  the model/analysis are the author's. The engine is a contributor, not an authority — and here it
  came up empty, which we state plainly.

## The sharp, simulable question
An "emergent jump" is under-identified: a smooth underlying capability under a nonlinear metric and a
genuine phase transition in the capability itself both produce a jump. **Is there a measurement that
separates them, and quantifies how much of an observed emergence is metric vs capability?**

## Minimal model (per-step capability × metric nonlinearity)
- Underlying per-step capability p(x) rises **smoothly** with log-compute x (sigmoid, width w).
- A task needs **k** correct steps; **exact-match** accuracy = p(x)^k. A **smooth metric** measures
  p(x) directly. A **genuine transition** instead has a near-discontinuous p_true(x) (width w_true ≪ w).

## The two diagnostics (both measurable on real scaling data)
1. **Apparent-threshold shift with task length k.** For a smooth capability the exact-match threshold
   x_k = x0 + w·logit(0.5^(1/k)) ≈ x0 + w·ln k — it **shifts to larger scale as k grows** (harder/longer
   tasks only *appear* to emerge later). For a genuine transition x_k is **k-invariant** (pinned to the
   real critical compute). The shift magnitude ∝ the underlying transition width w.
2. **Smooth-metric sharpness.** Under a smooth metric the mirage is **gradual** (small max-slope); a
   genuine transition **stays sharp**. "Does the jump survive a smooth metric?"

## Result (EMERGENCE.json, fig_emergence.png)
- Threshold shift over k=1→80: **mirage 4.5 vs genuine 0.71 (6.3×)**; closed form matches simulation.
- Smooth-metric sharpness: **mirage 0.25 vs genuine 1.67 (6.7×)**.
- Correction found while prototyping: exact-match *max-slope* in log-compute **saturates** with k
  (~0.5·ln2/w) rather than diverging — emergence under exact-match is not an unbounded discontinuity;
  it only *looks* abrupt because it departs from a long near-zero floor and its threshold shifts late.

All outputs UNVERIFIED_HYPOTHESIS; not a claim about any specific deployed model.

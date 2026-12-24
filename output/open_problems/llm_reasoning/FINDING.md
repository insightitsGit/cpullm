# FINDING — Discovery #7: a reasoning "collapse" is under-identified; a 2D measurement resolves it

**Status: UNVERIFIED_HYPOTHESIS.** Stylized model; not a claim about any specific deployed model.

## The contested claim
Apple's "Illusion of Thinking" reports that frontier reasoning models' accuracy **collapses**
past a complexity threshold (Tower of Hanoi), and reads this as "they don't really reason."
Lawsen's rebuttal says the collapse is an **output-token-budget artifact**. A third paper says
it's **partly real**. Separately, GSM-Symbolic shows accuracy drops under **surface
perturbations** — the signature of template matching. The field argues "artifact vs real"
qualitatively, with no way to decompose a given collapse.

## The model (one mixture, two mechanisms; complexity n = reasoning steps)
- **Pattern-matcher (PM):** succeeds within the memorized template support → cliff at the
  training boundary n_tr; **budget-invariant**; **fragile to surface perturbation** δ
  (a_PM ∝ e^(−λ_PM·δ)).
- **Budget-limited executor (EX):** n steps each correct w.p. (1−ε), answer needs length ∝ n ≤
  budget L → accuracy (1−ε)^n·1[n≤L]; cliff at **min(error-horizon, L)**; cliff **moves with L**;
  **perturbation-invariant**.
- **Real model = mixture** with executor weight w ∈ [0,1].

Both mechanisms produce a collapse, so "collapse ⇒ no reasoning" is under-identified.

## Results (SIM.json, fig_reason.png; 30 seeds, bootstrap CIs)
1. **Both collapse; only the executor's cliff moves with budget.** Collapse threshold n*:
   PM = 12.0 (pinned at the training boundary), EX L=16 → 16.2, EX L=28 → 22.9, EX unbudgeted →
   22.9 (now error-horizon-limited, ~22.8). Mixture (w=0.5, L=16) → 12.9 (PM dominates the low end).
2. **The two camps sit on orthogonal axes.** Sweeping w traces a clean monotone curve on the
   plane (budget-elasticity E_L = dn*/dL, perturbation-sensitivity S_δ):
   - w=0 (pure PM): **E_L = 0.00, S_δ = 0.83** (Illusion-rebuttal would find no budget rescue; GSM-Symbolic-type fragility).
   - w=1 (pure EX): **E_L = 0.98 (≈ closed-form 1), S_δ = 0.00** (collapse is a pure budget artifact).
   Conflating the Illusion-of-Thinking collapse (budget-elastic) with the GSM-Symbolic drop
   (perturbation-sensitive) is the core error: they are different failures on different axes.
3. **"Double the tokens" is a measurement, not just a rebuttal.** The fraction of the collapse
   recovered by doubling the output budget (L: 14→28) rises monotonically and ∝ w: 0.00 (w=0) →
   0.52 (w=1). So Lawsen's experiment, applied quantitatively, **measures how much of a given
   collapse was genuine-but-budget-limited** versus real pattern-matching.

## Closed-form anchors
- Pure EX, budget-limited regime (L < error-horizon): n* = L exactly ⇒ E_L = 1 (sim 0.98 ✓).
- Pure PM: n* = n_tr (12 ✓), E_L = 0, S_δ = λ_PM-driven (0.83).
- Error-horizon = ln2 / (−ln(1−ε)) = 22.8 steps ✓ — once L exceeds it, even a pure executor
  looks budget-invariant (an honest subtlety: budget-elasticity is high only where tokens bind).

## The decision-relevant takeaway
Don't ask "did it collapse?" (everything collapses). Measure **two numbers**: (i) does the
collapse threshold move when you raise the output budget, and (ii) does accuracy drop under
surface perturbations. Together they place a model/task on the pattern-matching ↔ genuine-but-
resource-limited plane, and the budget-rescue fraction quantifies w. Concrete, cheap experiment
on real models; reconciles all three papers.

## Files
- Code: `tools/research/open_problems/llm_reasoning/` (reason_collapse_sim, reason_collapse_plot).
- Data: `SIM.json`. Figure: `fig_reason.png`.
- Grounding: `output/open_problems/frontier_llm_reasoning_real_illusion/`; scan `SCAN.md`.

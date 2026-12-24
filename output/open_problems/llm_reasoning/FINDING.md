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

## Hardening — three stress tests (HARDEN.json, fig_reason_harden.png); all strengthen it
1. **Finite-sample measurability.** Estimating E_L from m problems/complexity-level, the PM camp
   (E_L→0) and the budget-limited-reasoning camp (E_L→1) have non-overlapping 95% intervals from
   **m ≈ 20** upward; the budget-rescue estimate of the executor weight w is essentially
   **unbiased** (true w=0.5 recovered as 0.50 for m=20…500). The protocol works at realistic
   benchmark sizes.
2. **Functional-form robustness.** Soft output budget (answer compression), power-law template
   coverage, and stretched-exponential difficulty all leave the orthogonal-axes structure intact:
   PM corner (E_L≈0, S_δ≈0.84), EX corner (E_L 0.78–0.98, S_δ=0). Not an artifact of the forms.
3. **Identifiability bound (honest refinement).** The budget axis identifies reasoning **only where
   tokens bind**. For w=1, as per-step error rises and the error-horizon H falls below budget L,
   budget-rescue falls 0.90 (H/L≈5) → 0.00 (H/L≈0.1) and E_L 1.0 → 0.0: a genuine reasoner with a
   high error rate looks budget-insensitive (masked). Must confirm tokens bind (model acknowledges
   truncation, as Lawsen noted) before reading budget-elasticity as reasoning.

**Hardened verdict:** the two-axis structure and the w-measurement survive finite samples and form
changes; the refinement is that the budget axis is faithful only in the token-bound regime.

## Real-LLM test (HANOI_LLM.json, HANOI_LLM_COT.json, fig_hanoi_llm.png) — empirical support
gpt-4o-mini on Tower of Hanoi (the Illusion-of-Thinking task), independent move-list verifier,
sweep disks × max_tokens × peg relabeling, answer-only + chain-of-thought, 5 reps.
- **Budget-ELASTIC (CoT, d=3):** accuracy 0.00 (b=128, trunc 5/5) → 0.60 (b=256) → 1.00 (b≥512,
  trunc 0/5). The *same model's* collapse is fully **rescued by raising max_tokens** — the
  truncation-bound executor signature, on a real model.
- **Budget-INVARIANT (answer-only, d=4):** 0.00 at every budget, **never truncated** — a competence
  limit tokens can't fix. Same model, opposite behaviour → the two corners of the diagnostic.
- **Mechanism:** truncation rate falls 1.0→0 across budget exactly where accuracy is rescued; stays
  0 where it isn't.
- **Perturbation axis:** d=3 CoT standard 1.00 vs relabeled+reworded 0.80 — real surface fragility.
- **Identifiability bound confirmed in data:** at d=4,5 CoT, raising budget removes truncation and
  emitted moves climb past optimal, yet final accuracy stays 0 — beyond competence the budget axis
  can't read "budget-limited" (matches hardening H3). Small-scale (1 model, 1 task, n=5):
  directional, not definitive, but confirms the core behaviour outside the stylized model.

## Files
- Code: `tools/research/open_problems/llm_reasoning/` (reason_collapse_sim, reason_collapse_plot;
  hardening reason_harden, reason_harden_plot).
- Data: `SIM.json`, `HARDEN.json`. Figures: `fig_reason.png`, `fig_reason_harden.png`.
- Grounding: `output/open_problems/frontier_llm_reasoning_real_illusion/`; scan `SCAN.md`.

# SCAN — Discovery #7: Is LLM reasoning genuine, or pattern-matching?

## The contested question
Do large reasoning models actually execute a generalizable algorithm, or do they
pattern-match memorized templates that break outside the training distribution? Three
recent papers openly disagree:

- **Apple, "The Illusion of Thinking"** (Shojaee et al., arXiv:2506.06941): frontier
  reasoning models show an accuracy **collapse** past a problem-complexity threshold
  (Tower of Hanoi, river-crossing), read as evidence that they do not truly reason.
- **"The Illusion of the Illusion of Thinking"** (Lawsen, arXiv:2506.09250): the collapse
  is largely a **test-setup artifact** — at the reported failure sizes the required move
  list exceeds the model's **output-token budget**; the models even acknowledge the cap.
- **"Rethinking the Illusion of Thinking"** (arXiv:2507.01231): the failures are **not
  purely** an output-length artifact — part is genuine cognition limits.
- Orthogonal evidence: **GSM-Symbolic** (Mirzadeh et al., arXiv:2410.05229) shows accuracy
  drops under **surface perturbations** (changed names/numbers, added irrelevant clauses),
  the signature of template matching rather than algorithm execution.

The field argues this qualitatively ("artifact" vs "real"). There is no quantitative
decomposition that says how much of a given collapse is which.

## Engine grounding (CPU-LLM Frontier)
- Corpus: 150 arXiv abstracts, query "large language model reasoning out-of-distribution
  length generalization compositional pattern matching memorization benchmark".
- Coverage gate **PASSED**: grade B, topic-document-share 0.90, 100 relation edges
  (a much cleaner corpus than the RL-reasoning scan, which needed `--force`).
- Frontier returned a **shortage** result (scoped_edges 22, 1 UNVERIFIED_HYPOTHESIS):
  it confirmed the terrain (LLM reasoning, puzzle solving, KG-grounded reasoning,
  generalization) but did **not** cleanly surface the Illusion-of-Thinking camps — the
  arXiv corpus is topically scattered across reasoning sub-areas. As with Discovery #6, the
  **sharp contested question is taken from the primary literature above**, and the engine's
  role here is terrain-grounding, not lead generation. The engine is a contributor, not an
  authority.

## The sharp, simulable question
A collapse of accuracy at high problem complexity is claimed as proof of "no real
reasoning." But a genuine-but-resource-limited algorithm *also* collapses — when the
solution outgrows the output/token budget. **Can one minimal model hold both camps, and is
there a measurement that separates "pattern-matching collapse" from "budget-limited
genuine-reasoning collapse"?**

## Minimal model (two separable mechanisms, indexed by complexity n = reasoning steps)
- **Pattern-matcher (PM):** succeeds iff the instance lies within the memorized template
  support → cliff at the **training-distribution boundary**; **budget-invariant**; **fragile
  to surface perturbation** δ.
- **Budget-limited executor (EX):** runs n steps, each correct w.p. (1−ε), and needs output
  length ∝ n ≤ L → cliff at **min(error-horizon 1/ε, budget L)**; the cliff **moves with
  budget L**; **invariant to surface perturbation**.
- **Real model = mixture** with executor weight w.

## The decisive diagnostic (2D)
1. **Budget-elasticity of the collapse threshold** ∂n*/∂L: PM = 0, EX = 1, mixture ∝ w.
2. **Perturbation-robustness** (accuracy drop under δ): PM large, EX ≈ 0, mixture ∝ (1−w).

Place any model/task on this plane. Prediction: the "Illusion of Thinking" collapse
(budget-elastic) and the GSM-Symbolic drop (perturbation-sensitive) are **different failures
on orthogonal axes**; conflating them is the error. Raising the output budget rescues a
collapse iff the model sits in the executor regime — a concrete, cheap experiment.

All outputs UNVERIFIED_HYPOTHESIS; not a claim about any specific deployed model.

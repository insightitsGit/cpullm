# Is LLM reasoning real, or pattern-matching? A 2-D diagnostic for "reasoning collapse"

**UNVERIFIED_HYPOTHESIS — minimal model. Not a claim about any specific deployed model.**

[Read the preprint (PDF)](llm-reasoning-collapse-diagnostic.pdf)

## The contested question
Apple's *"The Illusion of Thinking"* reports frontier reasoning models **collapse** past a
complexity threshold (Tower of Hanoi) → "they don't really reason." Lawsen's *"The Illusion of
the Illusion of Thinking"* shows the collapse coincides with the model running out of **output
tokens** → a measurement artifact. *"Rethinking the Illusion of Thinking"* says it's **partly
real**. Separately, *GSM-Symbolic* shows accuracy drops under **surface perturbations** → the
signature of template-matching. The field argues "artifact vs real" qualitatively, with no way
to decompose a given collapse.

## The reconciliation (one minimal model, two mechanisms)
A reasoner is a **mixture** (executor weight `w`) of:
- **Pattern-matcher** — cliff at the training-distribution boundary; **budget-invariant**;
  **fragile to surface perturbation**.
- **Budget-limited executor** — n steps, per-step error ε, answer needs length ∝ n ≤ budget L;
  cliff at min(error-horizon, L); cliff **moves with budget**; **perturbation-invariant**.

**Both mechanisms collapse at high complexity**, so "collapse ⇒ no reasoning" is
under-identified. Two measurements identify it:
1. **Budget-elasticity** of the collapse threshold `E_L = dn*/dL` — 0 for pattern-matching, 1
   for a budget-limited executor.
2. **Perturbation-sensitivity** `S_δ` — large for pattern-matching, 0 for an executor.

## Results (`SIM.json`, `fig_reason.png`; 30 seeds, bootstrap CIs)
- **Only the executor's cliff moves with budget**: n* = 12 (pattern-matcher, pinned) vs 16 → 23
  (executor, L: 16 → 28, until the error-horizon ≈ 23 binds).
- **The two camps sit on orthogonal axes**: sweeping `w` from 0 → 1 traces a monotone curve from
  (E_L=0.00, S_δ=0.83) — the *GSM-Symbolic* corner — to (E_L=0.98≈1, S_δ=0.00) — the *Illusion of
  Thinking* corner. Conflating the two collapses is the core error.
- **"Double the tokens" is a measurement**: the fraction of a collapse recovered by doubling the
  output budget is ∝ `w` (0.00 → 0.52), so the rebuttal's experiment *quantifies* how much of a
  collapse was genuine-but-budget-limited.

## Hardening (3 stress tests — is the diagnostic real?)
- **Finite-sample:** the two camps separate on the budget axis from **~20 problems per complexity
  level**, and the executor-weight estimate is unbiased (true w=0.5 → 0.50 at every sample size).
- **Functional forms:** soft output budget (answer compression), power-law template coverage, and
  stretched-exponential difficulty all preserve the orthogonal-axes structure (PM corner E_L≈0,
  S_δ≈0.84; EX corner E_L 0.78–0.98, S_δ=0).
- **Identifiability bound (honest refinement):** the budget axis identifies reasoning **only where
  tokens bind**. If per-step error makes the error-horizon H < budget L, a genuine reasoner looks
  budget-insensitive (rescue 0.90→0.00 as H/L: 5→0.1) — so confirm tokens bind before reading
  budget-elasticity as reasoning.

**Takeaway.** Don't ask "did it collapse?" (everything collapses). Measure whether the collapse
moves with the output budget and whether it survives surface perturbation. Those two numbers place
a model/task on the pattern-matching ↔ genuine-but-resource-limited plane, and the budget-rescue
fraction estimates `w`. Cheap to run on real models.

## Real-LLM test (gpt-4o-mini on Tower of Hanoi, independent verifier)
The prediction, checked on an actual model — `max_tokens` is the real output-budget knob:
- **Budget-ELASTIC (CoT, d=3):** accuracy **0% → 60% → 100%** as `max_tokens` goes 128 → 256 → 512,
  with truncation 5/5 → 0/5. The same model's collapse is **rescued purely by more tokens**.
- **Budget-INVARIANT (answer-only, d=4):** **0% at every budget, never truncated** — a competence
  limit tokens can't fix. Same model, opposite behaviour → both corners of the diagnostic, live.
- **Perturbation axis:** d=3 CoT standard **100%** vs relabeled+reworded **80%**.
- **Validity bound confirmed in data:** at d=4–5 CoT, budget removes truncation but competence caps
  final accuracy at 0 — matching the hardening's token-bound caveat. Small-scale (1 model, 1 task,
  n=5): directional, not definitive.

Run it (needs an OpenAI key on the environment, or `ANTHROPIC_API_KEY` set + a new session):
```
HANOI_PROVIDER=openai python tools/research/open_problems/llm_reasoning/hanoi_llm_test.py            # answer-only
HANOI_PROVIDER=openai HANOI_COT=1 python tools/research/open_problems/llm_reasoning/hanoi_llm_test.py # chain-of-thought
python tools/research/open_problems/llm_reasoning/hanoi_llm_plot.py                                   # -> fig_hanoi_llm.png
```

## Reproduce (simulation)
```
python tools/research/open_problems/llm_reasoning/reason_collapse_sim.py    # -> output/open_problems/llm_reasoning/SIM.json
python tools/research/open_problems/llm_reasoning/reason_collapse_plot.py    # -> fig_reason.png
```
CPU-only, < 1 min. Grounding scan: `output/open_problems/llm_reasoning/SCAN.md`.

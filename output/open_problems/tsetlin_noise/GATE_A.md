# Gate A — Tsetlin Machine label-noise robustness interaction (2026-12-29)

## Lead (PASSES Gate A)
In the **standard** Tsetlin Machine (TM), label-noise robustness is governed by an **interaction**
between clause count, specificity `s`, and vote margin `T` — a factorial nobody has run. Specific
sub-hypotheses:
- **H1 (clauses):** test accuracy under label noise degrades gracefully, and the degradation *rate*
  falls as clause count rises (more clauses = more voting/averaging over noisy evidence).
- **H2 (clauses × s interaction):** higher `s` makes clauses more specific (more literals), so they
  memorize noisy examples → more vulnerable; the noise-robust region is *many clauses + low/moderate s*.
- **H3 (theory check):** the unverified Grokipedia claim that label-noise error scales as ~`1/s`.

## Why it clears the gate (web-search layer)
- Two independent deep searches find **no systematic factorial** of label-noise degradation over
  clauses × s × T for the standard TM.
- A 2026 Quantum-Logic TM paper (arXiv:2608.18659) **explicitly defers** "a systematic sensitivity
  analysis over N, τ, clause multiplicity, and feedback schedules" to future work.
- Original TM paper (1804.01508): noisy-XOR at a **single** 40%-flip config, not a sweep.
- Drop Clause (2105.14506): robustness to **input corruption**, not label noise.
- Verification paper (2303.14464): higher `s` → more literals, fewer-literal models more accurate
  (clean accuracy) — a mechanism hint for H2, not a noise study.
- "error ~ 1/s" (Grokipedia): **no primary source found** → an open, testable claim.

## Honest caveats
- "Not found in search" is not proof of novelty; the TM community is small and some results live in
  theses/workshops. Two deep searches + an explicit "future work" statement make this a reasonable
  (not certain) novelty call.
- This is an **empirical robustness characterization** (+ a theory-claim check), a modest contribution,
  not a theoretical breakthrough. Value = genuinely unstudied + tests a stated prediction + CPU-cheap.

## Proposed experiment (CPU-native, fast, backprop-free)
- Model: standard TM. Implementation: try a reference library (`tmu` / `pyTsetlinMachine`) for
  correctness; fall back to a clean from-scratch NumPy TM (Type I/II feedback per 1804.01508).
- Task: binarized MNIST (a 2-class subset first; threshold pixels at 0.3), clean test set.
- Factor grid: label-noise rate η ∈ {0, .1, .2, .3, .4} × clauses ∈ {small…large} × s ∈ {low…high}
  × T. Multi-seed. Response: clean-test accuracy.
- Read interactions (clauses × s under noise), and fit accuracy-vs-s to test the ~1/s claim.
- UNVERIFIED_HYPOTHESIS throughout; Gate B before any posting.

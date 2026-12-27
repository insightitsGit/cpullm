# SCAN — Discovery #11: How does BatchNorm actually help?

**Status: UNVERIFIED_HYPOTHESIS.** Minimal deep MLP on MNIST; not a claim about any deployed network.

## The contested literature
- **Ioffe & Szegedy (2015):** BN works by reducing **internal covariate shift (ICS)** — the change in the
  distribution of a layer's inputs as upstream layers update.
- **Santurkar et al. (2018), "How Does Batch Normalization Help Optimization? (No, It Is Not About
  Internal Covariate Shift)":** BN models have *similar or worse* ICS (by a gradient-based definition),
  yet train better; the real mechanism is a **smoother loss landscape** (improved Lipschitzness of the
  loss and gradients), which permits larger stable learning rates. They even add noise *after* BN to
  raise ICS and show training is unharmed.
- **Caveats (reviews / later commentary):** Santurkar's ICS definition differs from Ioffe's and the
  evidence is partly qualitative; the smoothing theory "has challenges of its own"; a third line
  (Kohler 2018; Arora et al. 2019) attributes BN to **length–direction decoupling / auto-tuned LR**.
  Wikipedia (2024): experts *still* debate why BN works. No settled reconciliation.

## Engine grounding (coverage scaffold)
Per the documented CPU-LLM audit on ML-methodology prose, the Frontier node does not generate
typed-relation leads on results-style abstracts; for AI topics the engine is a coverage scaffold and the
lead comes from reasoning + simulation + a web novelty check.

## The sharp, simulable question
In the original debate ICS and smoothness are **confounded** — natural training changes both together.
Manipulate them **independently** with a 2×2 factorial on a deep MLP:

  {BN on / off}  ×  {inject non-stationary activation noise (raises ICS) / not}

and measure, per cell: ICS (Santurkar's gradient-shift definition), loss-landscape smoothness (loss and
gradient variation along the step direction), optimization speed (steps to a loss threshold), and the
maximum stable learning rate. **Which variable carries the optimization benefit?**

## Hypothesis
Optimization speed and max-stable-LR are **mediated by smoothness**, not ICS: BN improves smoothness and
speed *regardless* of injected ICS, and injecting ICS (at fixed BN) barely changes speed. The Ioffe
intuition is not baseless — ICS and smoothness are **correlated under natural training** (which is why
reducing ICS seemed to help) — but once smoothness is controlled, ICS has no causal effect. Both views
describe the same training runs; only smoothness is on the causal path.

## Diagnostic
- ICS_i = ‖g_i(before upstream step) − g_i(after upstream step)‖ (Santurkar).
- smoothness = loss variation and gradient-change along −g over a range of step sizes (lower = smoother).
- speed = steps to train-loss threshold; stability = max non-diverging LR on a grid.
- Prediction: partial correlation of speed with smoothness is strong; with ICS it vanishes once
  smoothness is controlled.

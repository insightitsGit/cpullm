# FINDING — Discovery #13: Lottery tickets — is the magic the init VALUES or the MASK?

**Status: UNVERIFIED_HYPOTHESIS.** LeNet-300-100 on MNIST, one-shot magnitude pruning; not a claim about any
deployed network.

## The reconciliation
Frankle & Carbin's "winning lottery numbers" framing (the specific init *values* are special) and the
structure/pruning skeptics (the *mask* carries the performance) are reconciled by a quantitative decomposition:
**the winning ticket is mostly MASK structure, and the initialization helps only through its SIGN, not its exact
magnitudes.** Zhou et al.'s "sign" observation, made quantitative and sparsity-resolved.

## What the simulation shows (LT.json, fig_lt.png)
At each sparsity we train the same pruned mask under four variants and partition the advantage:
- `winning` (winning mask + original init), `reinit` (winning mask + fresh init),
  `same_sign` (winning mask + |fresh init|·sign(w0)), `rand_mask` (random mask, matched per-layer sparsity).
- **mask** = winning − rand_mask; **init-total** = winning − reinit; **sign** = same_sign − reinit;
  **magnitude** = winning − same_sign.

| sparsity | winning | reinit | same-sign | rand-mask | **mask** | init-total | **sign** | **magnitude** |
|---|---|---|---|---|---|---|---|---|
| 0.50 | 0.943 | 0.941 | 0.943 | 0.935 | +0.008 | +0.002 | +0.002 | 0.000 |
| 0.80 | 0.944 | 0.928 | 0.944 | 0.919 | +0.025 | +0.016 | +0.016 | 0.000 |
| 0.90 | 0.942 | 0.914 | 0.939 | 0.886 | +0.056 | +0.028 | +0.026 | +0.002 |
| 0.95 | 0.935 | 0.916 | 0.929 | 0.854 | +0.081 | +0.019 | +0.013 | +0.006 |
| 0.97 | 0.921 | 0.889 | 0.916 | 0.648 | **+0.274** | +0.033 | +0.027 | +0.006 |

1. **The mask/structure dominates and grows with sparsity.** At 97% sparsity a matched random mask collapses to
   0.65 while the winning mask holds 0.92 (+0.274). The informative *structure* is the biggest single factor.
2. **The init helps only through its sign.** At every sparsity `sign ≈ init-total` (e.g. 0.027 vs 0.033 at 0.97):
   a same-sign reinit recovers almost all of the original init's benefit.
3. **Exact init magnitudes contribute ~0.** `magnitude` (winning − same-sign) is ≤0.006 everywhere — the
   specific "lucky numbers" are not what makes a ticket win.

## Interpretation
The winning ticket is **a trainable sparse connectivity (the mask) whose weights are seeded with the right
signs** — not a set of magically-valued weights. This reconciles the camps:
- **Frankle & Carbin (init matters):** correct, but the operative part of the init is its sign pattern, not the
  magnitudes; a fresh same-sign init trains just as well.
- **Structure / pruning skeptics (mask matters):** correct, and increasingly so at high sparsity, where the mask
  is nearly all of the advantage.
- **Zhou et al. (signs):** reproduced and made quantitative and sparsity-resolved.

## Honest scope / prior art
One architecture (LeNet-300-100 MLP), one dataset (MNIST), one-shot (not iterative) magnitude pruning, modest
sparsities, 2 seeds. The decomposition is a controlled ablation, not a causal proof, and iterative pruning /
conv/transformer nets at extreme sparsity could shift the split. Frankle & Carbin (2019), Zhou et al. (2019),
Ramanujan et al. (2020) are prior art; the contribution is the explicit mask/sign/magnitude partition tracked vs
sparsity.

## Files
- Code: `tools/research/open_problems/lottery_ticket/` (lt_sim.py, lt_plot.py).
- Data: `LT.json`. Figure: `fig_lt.png`. Scan: `SCAN.md`.

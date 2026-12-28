# Plasticity × Grokking discriminator — v3 + synthesis (UNVERIFIED_HYPOTHESIS)

**The tension.** Lyle et al. (CoLLAs 2025): grokking and plasticity share dynamics; the lever is the
*effective learning rate* (ELR). Spectral-collapse camp (2025): plasticity loss is driven by
*effective-rank / curvature collapse*; the fix is rank restoration. Which one gates grokking?

## v3 — the fair, harmful test

Depletion = 25 rounds of **random-label** fitting (teaches nothing reusable → no positive-transfer
confound). This produced a **severe, genuine rank collapse**: effective rank 87 → ~4–14, dormant
fraction **87–98%**. The manipulation check passes decisively — this is a real plasticity deficit.

| Condition | grok-step (mean, 2 seeds) | deficit recovered |
|---|---|---|
| fresh | 1600 | — |
| depleted | 2750 | — (deficit = +1150) |
| depleted + **ELR re-warm** | **1250** | **>100% (over-recovers, below fresh)** |
| depleted + rank-reset | 2150 | ~52% |

## Three-run synthesis

| Run | Depletion | Rank effect | Grokking | ELR lever | Rank lever |
|---|---|---|---|---|---|
| v1 | random-label, 3 rounds | **raised** rank (memorization trap) | delayed 1600→2350 | **rescues** → 1400 | n/a (no collapse) |
| v2 | structured continual, 15 rounds | collapsed 31% (**aligned**) | **faster** 1600→750 | moot | moot |
| v3 | random-label, 25 rounds | collapsed to ~4 (**harmful**, 87–98% dead) | delayed 1600→2750 | **fully rescues** → 1250 | partial → 2150 |

## Verdict (bounded)

In the modular-grokking setting, the **effective learning rate is the dominant causal lever** gating
grokking under plasticity loss:

1. A deficit that does *not* touch rank still blocks grokking and ELR rescues it (v1).
2. Effective-rank collapse is *not sufficient* to block grokking when the surviving subspace is
   task-aligned (v2, faster despite −31% rank).
3. Even a *severe, harmful* rank collapse (87–98% dormancy) is **fully** rescued by ELR re-warming,
   while rank restoration recovers only about half (v3).

This adjudicates the Lyle (ELR) vs spectral-collapse (rank) tension **in favor of the effective-LR /
optimization-dynamics account**, at least for modular-arithmetic grokking with an MLP under AdamW.

## Honest scope / limitations

- One task family (modular addition), one architecture (1-hidden-layer MLP), one optimizer (AdamW),
  p=71, 2 seeds per cell. Not a claim about transformers, other tasks, or any deployed model.
- The ELR lever (nominal-LR re-warm) and the rank lever (bottom-25% dormant-unit reset) are not
  perfectly matched in "strength"; the comparison is directional, not a calibrated effect size.
- "Effective rank" = participation ratio of hidden activations on a fixed probe; other rank/curvature
  measures (Hessian spectrum) were not computed. Rank restoration via unit reset is one of several
  possible rank interventions.
- UNVERIFIED_HYPOTHESIS: a surfaced-and-tested mechanism claim, not a peer-reviewed finding.

# Plasticity × Grokking discriminator — v1 pilot (UNVERIFIED_HYPOTHESIS)

**Question.** Does plasticity loss gate grokking, and is the causal lever the *effective learning
rate* (Lyle et al. 2025) or *effective-rank / curvature collapse* (spectral-collapse camp)?

**Setup.** Modular addition mod p=71, 1-hidden-layer MLP (d=128, h=256), AdamW, wd=2.0, full batch.
Depletion = 3 rounds of fitting random labels on the full input grid, then train the grok task.
Metrics tracked on a fixed probe: grok-step, participation-ratio effective rank, dormant fraction,
weight norm. 2 seeds per condition.

## Results (mean grok-step)

| Condition | grok-step | eRank@≤600 | start dormant |
|---|---|---|---|
| fresh | 1600 | 86.5 | — |
| depleted | 2350 | 89.5 | 0.0 |
| depleted + ELR re-warm | **1400** | 89.5 | 0.0 |
| depleted + rank-reset | 2350 | 89.5 | 0.0 |

## What v1 shows

1. **Plasticity depletion delays grokking** (1600 → 2350, ~+47%). Real effect.
2. **Effective-LR re-warming erases the delay** (→1400, as fast as fresh). Supports the Lyle account.
3. **Rank-reset does nothing** (→2350).

## The honest caveat (why v1 does NOT yet adjudicate)

The **manipulation check fails for the rank arm**: our random-label depletion did *not* collapse
effective rank — eRank was slightly *higher* in depleted nets (89.5 vs 86.5). Random-label fitting
parks the net in a **high-rank memorized basin**, the opposite of the rank-collapse phenotype the
spectral camp describes. So the rank-reset lever had **nothing to act on**, and its null result is
**not** evidence against the rank account — it is a weak test.

Interpretation: at this setting, "plasticity loss" delays grokking via a high-rank memorization trap,
and raising the effective LR helps escape it. This is consistent with Lyle, but does **not** rule out
that a *genuinely rank-collapsed* net would be rescued by rank restoration instead.

## v2 (planned)

Induce the real loss-of-plasticity phenotype: a **continual sequence of structured tasks** (shifting
modulus/operation, ~15–30 rounds) known to collapse effective rank and grow dormant units. Re-run the
discriminator only once the manipulation check confirms rank actually dropped vs fresh. Then ELR-rewarm
vs rank-restore is a fair head-to-head.

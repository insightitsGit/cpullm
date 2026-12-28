# Plasticity × Grokking discriminator — v2 (UNVERIFIED_HYPOTHESIS)

**Change from v1.** v1's random-label depletion did not collapse effective rank (it raised it:
high-rank memorization trap). v2 induces a continual sequence of 15 **structured** modular tasks
`y = (a + s_t*b) mod p` (varying multiplier s_t), to produce the real rank-collapse phenotype, with
effective rank tracked through depletion as the manipulation check.

## Results (mean grok-step, 2 seeds, p=71, AdamW wd=2.0)

| Condition | grok-step | start eRank (from ~94) | start dormant |
|---|---|---|---|
| fresh | 1600 | — | — |
| depleted | **750** | 64.4 | 2–4% |
| depleted + ELR re-warm | 750 | 64.4 | 2–4% |
| depleted + rank-reset | 750 | 64.4 | 2–4% |

## What v2 shows

1. **Manipulation succeeded:** continual structured depletion collapsed effective rank ~31%
   (94 → 64) and produced a few dormant units. This is the phenotype v1 lacked.
2. **Rank collapse did NOT prevent grokking** — depleted nets grokked *faster* (750 vs 1600).
3. **Interventions were moot:** grokking completed (~750) before the first scheduled intervention
   (step 800), so ELR/rank levers had no opportunity to act.

## The confound (honest)

The structured pre-tasks share the target's feature basis, so depletion induced **positive transfer**
(the net arrives pre-equipped with modular-arithmetic features) alongside rank collapse. Rank fell,
but into a subspace *aligned* with the target task. So v2 cannot attribute the speed-up to rank
collapse per se; it conflates rank collapse with helpful transfer.

## Combined v1 + v2 read

- v1: a deficit that does **not** touch rank (memorization trap) **blocks** grokking, and
  **effective-LR re-warming rescues it**.
- v2: a **31% effective-rank collapse** (aligned) does **not** block grokking.

Together these lean toward the **effective-LR / optimization-dynamics account**: effective-rank
collapse is, in these regimes, neither necessary nor sufficient to gate grokking, whereas the
effective-LR lever moves it. **Open gap:** neither run built a rank-collapse deficit that is
*harmful* (features orthogonal to the target). v3 targets exactly that.

## v3 (planned)

Depletion that collapses rank with **non-transferring** content: many rounds (~25) of random-label
fitting (random labels teach nothing reusable), tracking eRank to confirm eventual collapse. If this
yields a genuine, harmful deficit, run the ELR-vs-rank-restore head-to-head with the interventions
scheduled early enough to act.

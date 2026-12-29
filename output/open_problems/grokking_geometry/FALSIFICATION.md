# A1 → T0 attempt: falsification design (pipeline v2, gate 3) — 2026-12-29

**Claim under test (A1, currently T3).** Muon's grok-speed advantage over AdamW *increases with the
geometric misalignment between the train and validation low-loss regions.*

**Two upgrades over the T3 version** (both audits demanded these):
1. **Direct geometric misalignment measure**, not the train-fraction proxy:
   - *Primary:* gradient alignment `cos(∇θ L_train, ∇θ L_val)` tracked through training; the
     memorization-phase misalignment `M = 1 − mean cos` over steps where train_acc≥0.9 > test_acc.
     (Pre-grok the two gradients point apart; that angle *is* the basin misalignment.)
   - *Secondary:* basin offset — weight-space distance from the train optimum after re-optimizing on val.
2. **A 1-layer transformer**, not only the MLP.

**Manipulation independent of data fraction.** Hold |train| fixed (frac=0.5) and vary the *split
structure* to produce a RANGE of measured misalignment: `random` vs structured block-holdouts
(`block_a`, `block_sum`). Misalignment is then *measured*, not assumed. Data fraction also swept
separately as a secondary axis (to connect to the old proxy).

## Pre-stated kill / downgrade conditions (decided BEFORE running)
- **KILL (claim false):** across the measured-misalignment range on the transformer, Muon's advantage
  `A = grok_step_adamw − grok_step_muon` shows no positive association with measured misalignment `M`
  (Spearman ρ CI includes 0, or is negative) across seeds.
- **KILL (manipulation invalid):** the direct measure `M` does not actually vary across split structures
  (manipulation check fails) — then the whole design can't test the claim.
- **CANNOT-TEST:** the transformer does not grok within the CPU budget.
- **DOWNGRADE to T1 (boundary):** the interaction holds on the MLP (old result) but NOT on the
  transformer → an architecture boundary, written honestly as such.
- **T0 only if:** the interaction (positive A–M association) holds on the transformer with the DIRECT
  measure, multi-seed, with CIs excluding 0, AND the manipulation check passes.

## What would make this a genuine discovery (T0)
Not "Muon helps grokking" (known) and not "misalignment matters" (known) — but that the *optimizer's
advantage is governed by a directly-measured geometric quantity*, holding on a transformer. That
specific governing relationship is what the literature has not shown.

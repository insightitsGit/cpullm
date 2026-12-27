# SCAN — Discovery #13: Lottery tickets — is the magic in the init VALUES or the MASK?

**Status: UNVERIFIED_HYPOTHESIS** (LeNet-300-100 on MNIST; not a claim about any deployed network).

## The debate
- **Frankle & Carbin (2019), LTH:** a sparse subnetwork + its *original initialization* trains to match the
  dense net. Framing: the specific lucky init values ("winning lottery numbers") matter — reinit the same mask
  and it fails.
- **Zhou et al. (2019), "Deconstructing Lottery Tickets":** what matters about the init is largely its **sign**;
  the `large_final_same_sign` mask gives the best supermask by a wide margin. Masks alone (supermasks) already
  beat chance untrained.
- **Ramanujan et al. (2020), "What's Hidden in a Randomly Weighted Network":** a mask on a *random* network can
  match a trained dense net — the **mask/structure** can carry the performance.
- **Liu et al. (2019), "Rethinking the Value of Network Pruning":** at scale, pruned structures retrained from
  scratch can match — exact init less special.
- **2026 Bayesian-LTH preprint:** "both" init and mask matter; layerwise sparsity ratios are a crucial ingredient.

No clean quantitative decomposition of *how much* each factor contributes, or how the split shifts with sparsity.

## Novel contribution (the hypothesis)
A single controlled ablation that **partitions the winning-ticket advantage into three components — mask
structure, init SIGN, init MAGNITUDE — and tracks the partition vs sparsity.** Hypothesis:
- The **mask structure** carries most of the advantage at moderate sparsity (winning mask >> random mask).
- The init contributes **mainly through its SIGN**, not its exact magnitudes (same-sign reinit ≈ original init;
  full reinit noticeably worse).
- Exact init **magnitudes** ("the lucky numbers") contribute little once mask + sign are fixed.
- As sparsity grows, the init-sign term grows in importance (the ticket gets more fragile).

This reconciles LTH (init matters — via sign) with the pruning/structure skeptics (mask carries most), and makes
the Zhou "sign" result quantitative and sparsity-resolved.

## Simulable design
LeNet-300-100 (784-300-100-10) on MNIST. One-shot magnitude pruning to a target sparsity. Train these variants
from the same pruned mask (per-layer sparsity held equal) and compare test accuracy vs sparsity:
1. **winning**: winning mask + original init (the LTH ticket).
2. **reinit**: winning mask + fresh random init (does exact init matter?).
3. **same-sign**: winning mask + |fresh init| x sign(original init) (keep sign, randomize magnitude).
4. **rand-mask**: random mask, same per-layer sparsity + original init (does mask structure matter?).
Decompositions: mask = winning − rand-mask; init-total = winning − reinit; sign = same-sign − reinit;
magnitude = winning − same-sign.

## Engine role
Per the documented engine audit, the lead is reasoning + simulation + web novelty check; the CPU-LLM engine is a
coverage scaffold on ML-methodology prose.

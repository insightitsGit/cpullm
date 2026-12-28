# HARDEN — Discovery #11 (BatchNorm): stress tests

**Status: UNVERIFIED_HYPOTHESIS.** Deep MLP on MNIST. Honest, mixed outcome.

Core claims tested: (a) BN's optimization benefit (faster, larger stable LR) is robust; (b) it tracks **gradient
conditioning**, not ICS.

## H1 — architecture robustness (STRONG confirm)
Plain vs BN across four architectures (depth 5, depth 9, width 128, tanh activation). BN is faster in **every**
one (e.g. 330→85, 1200→115, 825→70, 280→115 steps) and reaches a higher max stable LR (1.0 vs ≤0.3) in every
one. The speed/large-LR benefit is not an artifact of the one architecture in the main finding.

## H2 — alternative conditioner / LayerNorm (REFINES the claim)
Falsifiable prediction: if generic gradient conditioning (not BN's specific batch-statistics) carried the
benefit, a different normalizer (LayerNorm) should also train fast at high LR. **It does not** on this MLP:
plain 675, **BN 65**, LayerNorm 535 steps; max-LR plain 0.0, BN 1.0, LayerNorm 0.1. LayerNorm helps only mildly.
→ Honest refinement: on a fully-connected net, BN's conditioning advantage is substantially **specific to
per-feature batch standardization**; it is not reproduced by any normalization. The claim narrows from "generic
conditioning" to "the conditioning that BN's batch-statistics standardization provides."

## H3 — decoy: ill-condition without touching ICS (SUPPORTS, with nuance)
Detune the initialization gain of a plain net (a pure conditioning knob) and watch speed. Speed moves strongly
and **tracks the max stable LR** (corr(speed, max-LR) = −0.84), while ICS varies only modestly — conditioning,
not ICS, is the lever. The relationship is non-monotone (an intermediate gain ≈2 is best; both extremes stall),
as expected for an init-scale knob.

## Honest caveats
- The ICS proxy is only interpretable for networks that are actually training; a stalled plain net reads
  artifactually low ICS (flat gradients). So H1/H3's ICS column is not a clean bystander test — the clean ICS
  dissociation remains the main finding's matched noisy-BN sweep (triple ICS at fixed BN, speed unchanged).
- H2 is a partial negative: it bounds the claim rather than confirming the strongest version.

## Verdict
The **robust, surviving** statements: BN's faster-training / larger-stable-LR benefit holds across architectures
(H1), and optimization speed tracks gradient conditioning (max stable LR), which an init-gain knob moves while
ICS stays roughly fixed (H3). The **refined** statement: this conditioning is largely specific to BN's
batch-statistics standardization — LayerNorm does not reproduce it on an MLP (H2).

Files: `bn_harden.py`, `bn_harden_plot.py`, `HARDEN.json`, `fig_bn_harden.png`.

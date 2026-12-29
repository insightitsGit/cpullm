# Model-collapse accelerators saturate rather than compound: a scoped interaction result

**Status: UNVERIFIED_HYPOTHESIS · Tier T3 (scoped prototype interaction).** Result shown in a
minimal recursive-training model only; framed "in this setting", not as a real-system claim.
CPU-only. Generated via the CPU-LLM evidence engine (lead) → prototype → honest tiering.

## Summary
Two documented drivers of generative **model collapse** — **selection bias** (keeping
high-likelihood / low-"surprise" synthetic samples) and **finite sampling** (small per-generation
sample size) — are widely assumed to *compound* when both are present. We test that assumption
directly with a 2×2 factorial in a minimal recursive-GMM model. They do **not** compound. Their
combined effect is **sub-additive** (they saturate): interaction = −0.85 effective modes,
95% CI [−1.19, −0.53] over 40 seeds. The combined collapse (3.11 effective modes lost) is
statistically indistinguishable from the *larger single* effect (selection bias, 3.18) and well
below the additive prediction (3.96). Mechanistically, both accelerators destroy the **same tail
modes**, so once the dominant one has acted, the second adds little.

## Where the lead came from
The CPU-LLM engine, run over a 60-paper arXiv corpus on "model collapse / synthetic data"
(Frontier + Deepen), repeatedly produced leads of the form *"two accelerators jointly drive model
collapse, and their effects may compound"* and flagged the **compounding** itself as unverified
(`lead_status = needs_semantic_resolution`: the sources prove each single effect but not their
joint behaviour). This prototype tests exactly that unverified piece.

## Method (minimal recursive-GMM)
- Ground truth: mixture of K=8 Gaussians in 2-D, 3 of them rare/tail modes (lower prior mass).
- Recursive training: each generation fit a K-component GMM (EM) to the current data, then
  generate the next generation's data (pure replacement, γ=0).
- **A — selection bias** (off/on): on = keep only synthetic samples with fitted density ≥ median
  (a "keep the likely ones" / low-perplexity siloed filter).
- **B — finite sampling** (off/on): on = small per-generation sample (M=250) vs off (M=2000);
  finite sampling is the canonical Shumailov collapse driver.
- 2×2 factorial × 40 seeds, 15 generations. Collapse metric: **effective modes lost** =
  exp(entropy of nearest-true-center assignment) at gen 0 minus at gen 15 (continuous).
- Interaction = dAB − (dA + dB), with dX = (collapse in cell X) − (collapse with neither),
  bootstrap 95% CI (5000 resamples).

## Result
| cell | effective modes lost (gen0→15) |
|---|---|
| neither | 0.33 |
| selection only (A) | 3.50  (dA = 3.18) |
| finite-sampling only (B) | 1.11  (dB = 0.78) |
| both | 3.44  (dAB = 3.11) |
| **additive prediction** (dA+dB) | **3.96** |
| **interaction** dAB−(dA+dB) | **−0.85, 95% CI [−1.19, −0.53]** |

![interaction figure](fig_collapse_interaction.png)

## Falsification (pre-stated, Gate 3)
Before running we fixed: interaction CI **includes 0** → additive/null (T1); **> 0** →
super-additive/compounding (the lead's conjecture); **< 0** → sub-additive. Outcome: CI entirely
below 0 → **sub-additive**. The "effects compound" conjecture is **falsified in this setting**; the
supported statement is saturation.

A methodological note: a first version used *real-data fraction* as factor B; it had a negligible
main effect in a well-specified GMM (dB ≈ 0.08), making the interaction test uninformative. We
replaced B with finite sampling (a real main effect) so both factors genuinely accelerate collapse
before testing their interaction. Both versions are kept (`RESULT_v1_realfraction.json`,
`RESULT.json`).

## Prior-art + delta (Gate 1/2)
- **KIND:** interaction / measurement (how two accelerators *combine*), not a new single mechanism.
- **Closest work:** model-collapse studies characterise *single* accelerators — finite sampling
  (Shumailov et al., Nature 2024), selection/perplexity ("least-surprising" docs, arXiv 2410.12341),
  siloed selection (arXiv 2606.13732). None reports a factorial *interaction* between accelerators.
  The super-/sub-additive framework is standard in ecology/epidemiology and used once for
  MoE-quantization error (Dec 2026), but not for model collapse.
- **Delta:** a controlled factorial showing the combination is **sub-additive (saturating)** —
  i.e., the common assumption that accelerators stack is wrong in this minimal model; mitigating the
  *dominant* accelerator captures most of the achievable benefit.

## Why T3 (and not higher)
This is a minimal 2-D GMM, not a real generative system; per our standing rule a toy-only
interaction caps at T3. The result is "in this setting". It graduates toward T1-real/T3-hardened
only after the next experiment.

## Next experiment (tier-raising)
Repeat the 2×2 (selection × finite-sampling) on the **VAE/MNIST** recursive-collapse harness
(Discovery #5 infra), measuring class-entropy collapse via a frozen classifier. Pre-registered
prediction: if saturation is real, combined class-entropy loss ≈ the dominant single accelerator,
with interaction CI < 0. A super-additive result there would overturn this prototype.

## Provenance
- Lead: `output/open_problems/gpt10/kb/t08/frontier_raw.json` (engine Frontier+Deepen, cited).
- Prototype: `tools/research/open_problems/gpt10/collapse_interaction/collapse_interaction.py`.
- Result: `output/open_problems/gpt10/collapse_interaction/RESULT.json` (40 seeds); figure same dir.
- Every claim is UNVERIFIED_HYPOTHESIS; promotion blocked pending the VAE/MNIST harden.

## Benchmark row (Gate 6)
| hypothesis | date | closest prior | delta (+KIND) | tier | reproduction |
|---|---|---|---|---|---|
| two collapse accelerators compound | 2026-12-29 | single-accelerator collapse (Shumailov; 2410.12341; 2606.13732) | factorial interaction is sub-additive/saturating (interaction) | T3 | 40 seeds, CI [−1.19,−0.53]; real-net pending |

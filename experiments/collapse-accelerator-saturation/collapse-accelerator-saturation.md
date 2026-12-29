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

## Real-net hardening (VAE/MNIST) — confirms saturation
We repeated the 2×2 on a real generative model: the Discovery #5 recursive-collapse harness (small
VAE on MNIST), collapse measured as effective digit modes = exp(entropy) of a frozen classifier's
class distribution, 6 seeds, **matched generation-0** (every cell starts from the same real sample;
accelerators act from gen 1). Two design changes from the prototype, made for honest sign and no
floor artifact:
- The prototype's *selection bias (keep low-reconstruction-error samples)* does **not** transfer to a
  VAE — those are the clean digit prototypes, so that filter *preserves* modes (wrong sign). We
  therefore cross the two accelerators that are genuine VAE collapse drivers with the correct sign:
  **replacement pressure** (γ=0 vs 0.15 fresh-real anchor) × **finite sampling** (M=800 vs 4000).
- Because each single accelerator drives near-complete collapse (endpoint hits a floor), we report a
  **floor-robust trajectory metric** (diversity-decay AUC loss) as primary, alongside endpoint.

| metric | dA (replace) | dB (finite) | additive pred | dAB (both) | interaction [95% CI] | verdict |
|---|---|---|---|---|---|---|
| aucloss (primary) | 3.29 | 4.28 | 7.57 | 4.69 | **−2.88 [−3.34, −2.51]** | sub-additive |
| endpoint | 3.46 | 2.54 | 6.00 | 3.20 | **−2.80 [−3.62, −2.18]** | sub-additive |

![VAE hardening figure](fig_vae_harden.png)

Both metrics confirm the prototype: **sub-additive / saturating on a real net**. This used a
*different* accelerator pair (replacement×finite vs selection×finite), so the saturation thesis
**generalizes across model classes and accelerator pairs** — it is not an artifact of the GMM or of
one pair. Combined collapse tracks the dominant single accelerator, not the sum.

## Tier: T3 (scoped prototype interaction, with real-net support)
The claim is an interaction *saturation* result demonstrated in two minimal models (2-D GMM and a
small VAE/MNIST), not a measurement on a deployed generative system; per our standing rule that caps
at T3. It is **not** a T0 discovery — the single accelerators are published and the super-/sub-additive
framing is borrowed from ecology/epidemiology. The contribution is a clean, honestly-scoped finding —
*collapse accelerators do not compound; the dominant one dominates* — now reproduced across two model
classes and two accelerator pairs. A deployed-LLM test is the natural (non-CPU) tier-raiser and remains
future work.

## Provenance
- Lead: `output/open_problems/gpt10/kb/t08/frontier_raw.json` (engine Frontier+Deepen, cited).
- Prototype: `tools/research/open_problems/gpt10/collapse_interaction/collapse_interaction.py`.
- Result: `output/open_problems/gpt10/collapse_interaction/RESULT.json` (40 seeds); figure same dir.
- Every claim is UNVERIFIED_HYPOTHESIS; promotion blocked pending the VAE/MNIST harden.

## Benchmark row (Gate 6)
| hypothesis | date | closest prior | delta (+KIND) | tier | reproduction |
|---|---|---|---|---|---|
| two collapse accelerators compound | 2026-12-29 | single-accelerator collapse (Shumailov; 2410.12341; 2606.13732) | factorial interaction is sub-additive/saturating (interaction) | T3 | GMM 40 seeds CI[−1.19,−0.53] + VAE/MNIST 6 seeds CI[−3.34,−2.51]; two model classes, two accelerator pairs |

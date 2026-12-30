# Sub-additive interactions between model-collapse accelerators in recursive generative models

**Status: UNVERIFIED_HYPOTHESIS · Tier T3 (scoped prototype interaction).** Demonstrated in minimal
models (a 2-D GMM and a small VAE/MNIST), not a deployed-system claim. CPU-only. Lead surfaced by the
CPU-LLM evidence engine; tested by independent experiment; claims deliberately scoped to the evidence.

## Summary
Several drivers of generative **model collapse** are documented in isolation — finite sampling,
replacement pressure (low real-data fraction), and selection toward high-likelihood/low-"surprise"
samples. The literature often describes combined pressures as *amplifying* or *compounding* collapse
(e.g. ForTIFAI, arXiv:2509.08972). We test that directly with 2×2 factorials and a dose-response grid.
When two accelerators **both act strongly**, their combination is **sub-additive** (they *saturate* —
the joint effect is less than the sum of the separate effects), not super-additive. This holds across
two model classes and two accelerator pairs, and across three aggregate diversity metrics. It is,
however, **dose-dependent**: at weaker accelerator strengths the interaction is not statistically
resolvable. The practical reading, offered as a hypothesis: when fighting collapse, the dominant
accelerator dominates — mitigating it captures most of the benefit; stacking mitigations of weaker
secondary accelerators yields diminishing returns.

## Where the lead came from
The CPU-LLM engine, run over a ~60-paper arXiv corpus on model collapse (Frontier + Deepen), repeatedly
produced leads of the form *"two accelerators jointly drive collapse, and their effects may compound,"*
flagging the **compounding** as unverified (`lead_status = needs_semantic_resolution`: the sources prove
each single effect, not their joint behaviour). This note tests exactly that unverified piece.

## Novelty, split into three claims (honest placement)
- **(strong) The interaction measurement.** A controlled factorial measuring whether two collapse
  accelerators combine super- or sub-additively. To our literature search this specific measurement is
  not reported; collapse work studies *single* accelerators or uses loose "amplify/compound" language.
- **(weaker) The saturation reading.** That the combination saturates because the accelerators attack the
  same vulnerable (tail) structure. Our data are *consistent with* this but do not establish it.
- **(weakest) The mitigation recommendation.** "Fix the dominant accelerator first" follows *if* saturation
  is general; it is a hypothesis, not a demonstrated strategy.

## Prototype: minimal recursive-GMM
**Model.** Ground truth = mixture of 8 Gaussians in 2-D, 3 rare/tail modes. Each generation fits an
8-component GMM (EM) to the current data and generates the next (replacement). **A — selection bias**:
keep only synthetic samples with fitted density ≥ a quantile threshold ("keep the likely ones"). **B —
finite sampling**: small per-generation set vs large. Collapse = effective modes (exp-entropy of
nearest-true-center assignment) lost over 15 generations. **Interaction** I = dAB − (dA + dB), baseline =
neither; computed per seed, bootstrap 95% CI over seeds.

At a strong dose (keep top-50%, M=250), 40 seeds: **I = −0.85, 95% CI [−1.19, −0.53]** → sub-additive.
Both single effects are real (dA = 2.71, dB = 0.78); combined (dAB = 2.88) falls well below the additive
sum (3.49).

![prototype figure](fig_collapse_interaction.png)

*Methodology note.* A first version used real-data fraction as B; it had negligible main effect in a
well-specified GMM (dB ≈ 0.08), making the interaction test uninformative, so B was changed to finite
sampling (a genuine accelerator). Both runs are preserved (`RESULT_v1_realfraction.json`, `RESULT.json`).

## Robustness (reviewer response): the result is real but dose-dependent
We ran a **dose-response grid** (selection keep-fraction ∈ {0.75, 0.5, 0.25} × sample size ∈
{1000, 500, 250}, 12 seeds each) and recomputed the 2×2 interaction at every dose pair.

![robustness figure](fig_robustness.png)

- **Dose-dependence.** Only the cells where *both* accelerators act strongly are significantly
  sub-additive (2/9 with 95% CI < 0: keep=0.5/M=250 → −0.59 [−0.98,−0.19]; keep=0.25/M=250 → −0.88
  [−1.44,−0.28]). At larger M the finite-sampling main effect is small (dB ≈ 0.3), so no interaction is
  resolvable there — uninformative rather than additive. **Honest statement:** sub-additivity holds where
  both accelerators meaningfully act; it is not a universal across all strengths.
- **Metric-robustness.** At the strong dose (24 seeds), the interaction is sub-additive on three aggregate
  diversity metrics — effective modes −0.71 [−1.04,−0.38], modes-covered −0.58 [−1.12,−0.04], class
  entropy −0.11 [−0.19,−0.04] — but the **direct rare-mode count is additive** (+0.12 [−0.29,+0.54]). The
  sign is not metric-specific on aggregate diversity, but we do not claim it on the tail-count metric.
- **Mechanism probe.** Taken alone, selection and finite sampling lose **largely the same tail modes**:
  tail-mode Jaccard overlap 0.81 (all-modes 0.42, 24 seeds). This is *consistent with* their attacking the
  same vulnerable structure — but the additive tail-count interaction above keeps us from asserting the
  mechanism. We therefore say: **consistent with overlapping effects on vulnerable modes; not established.**

## Pre-stated falsification
Before running we fixed: interaction CI **includes 0** → additive/null; **> 0** → super-additive (the
lead's conjecture); **< 0** → sub-additive. At strong doses the CI is entirely below zero → sub-additive;
the "compound" conjecture is **falsified** there. The dose grid shows the effect weakens and becomes
unresolvable as either accelerator weakens.

## Real-network hardening (VAE/MNIST)
We repeated the factorial on the Discovery #5 recursive-collapse harness (small VAE on MNIST), collapse =
effective digit modes = exp(entropy) of a frozen classifier's class distribution, 6 seeds, **matched
generation-0** (every cell starts from the same real sample; accelerators act from gen 1). Two deliberate
changes keep signs honest: (i) selection-by-reconstruction does not transfer to a VAE (low-error samples
are the clean prototypes, so that filter *preserves* modes — wrong sign); we therefore cross the two
accelerators with correct sign in a VAE, **replacement pressure** (γ=0 vs 0.15) × **finite sampling**
(M=800 vs 4000), i.e. a *different* pair, which also tests generality; (ii) each single accelerator nearly
fully collapses the VAE (endpoint floor), so the primary metric is a **floor-robust trajectory** AUC loss.

**Statistics (precise).** Seeds are paired across all four cells (identical gen-0 sample per seed); the
interaction is computed per seed; the bootstrap resamples those per-seed interaction values (5000 draws).

| metric | dA (replace) | dB (finite) | additive pred | dAB (both) | interaction [95% CI] | verdict |
|---|---|---|---|---|---|---|
| aucloss (primary) | 3.29 | 4.28 | 7.57 | 4.69 | **−2.88 [−3.34, −2.51]** | sub-additive |
| endpoint | 3.46 | 2.54 | 6.00 | 3.20 | **−2.80 [−3.62, −2.18]** | sub-additive |

![VAE hardening figure](fig_vae_harden.png)

The VAE cells are in the **strong-dose regime** (γ=0, M=800) — exactly where the GMM grid shows
sub-additivity — so the two experiments agree, via a different accelerator pair and model class. This
supports generality of the *strong-dose* sub-additivity; it is not evidence about weak-dose regimes.

### VAE robustness across capacity and seeds (reviewer response)
To check the VAE verdict is not an artifact of one architecture or seed set, we re-ran the full factorial at
three capacities — small (hidden 200 / latent 10), base (400/20), large (400/40) — with **8 seeds each**
(8 × 3 configs × 4 cells = 96 recursive-collapse runs).

| config | interaction (aucloss) [95% CI] | interaction (endpoint) [95% CI] | verdict |
|---|---|---|---|
| small (H200 Z10) | −2.46 [−2.72, −2.24] | −3.62 [−4.01, −3.26] | sub-additive |
| base (H400 Z20) | −2.93 [−3.30, −2.62] | −2.93 [−3.56, −2.37] | sub-additive |
| large (H400 Z40) | −1.22 [−1.39, −1.05] | −0.20 [−0.34, −0.05] | sub-additive |

![VAE multi-config robustness](fig_vae_multiconfig.png)

The strong-dose sub-additive verdict is **robust to VAE capacity and to 8 seeds**; magnitude shrinks with
capacity (a larger VAE has more head-room before saturating) but the sign is stable across all three. Still one
model class and one accelerator pair, strong-dose regime.

## Tier and scope
**Tier T3** (scoped prototype interaction). Two minimal models (2-D GMM, small VAE/MNIST), CPU-only, rank/
bootstrap statistics over multiple seeds. **Not** a T0 discovery (single accelerators are published; the
super-/sub-additive framing is borrowed from ecology/epidemiology). Scope limits, stated plainly: two
accelerator pairs (not all pairings), two model classes (one small VAE config, not generative models
generally), and sub-additivity demonstrated in the **strong-dose** regime. A deployed-LLM factorial, more
VAE seeds/configs, and a VAE dose-response are the natural tier-raisers and remain future work.

## Related work
- Shumailov et al. (2024, Nature) — recursive collapse in GMMs and VAEs, loss of distributional tails.
- *When Sample Selection Bias Precipitates Model Collapse* (arXiv:2606.13732) — biased selection dominates;
  adding synthetic volume fails to counteract it. **Consistent with** our "dominant accelerator dominates"
  reading (and so that sub-claim is not novel).
- *ForTIFAI* (arXiv:2509.08972 / Nature s44387) — collapse "amplified by approximation errors and finite
  sampling"; uses the loose compounding language our controlled factorial refines to sub-additive.
- *A Probabilistic Perspective on Model Collapse* (arXiv:2505.13947); *Rate of Model Collapse*
  (arXiv:2412.17646); *Predicting Rare-Mode Collapse* (arXiv:2611.30897) — rate/rare-mode framing.
To our search, none reports a controlled factorial measuring the super-/sub-additive *interaction* of two
accelerators — the contribution here.

## Provenance / reproducibility
- Lead: `output/open_problems/gpt10/kb/t08/frontier_raw.json` (engine Frontier+Deepen, cited).
- Code: `collapse_interaction.py` (prototype), `collapse_robustness.py` (dose/metric/overlap),
  `vae_interaction.py` (real-net). Raw: `RESULT.json`, `ROBUSTNESS.json`, `VAE_HARDEN.json`. Figures as
  released. GMM 40 seeds (base) / 12–24 (robustness); VAE 4 cells × 6 seeds, matched gen-0, ~341 s / 4 cores.

## Benchmark row
| hypothesis | date | closest prior | delta (+KIND) | tier | reproduction |
|---|---|---|---|---|---|
| two collapse accelerators compound | 2026-12-29 | single-accelerator collapse (2606.13732; 2509.08972; Shumailov 2024) | controlled factorial: strong-dose interaction is sub-additive, dose-dependent (interaction measurement) | T3 | GMM 40-seed base CI[−1.19,−0.53] + 9-cell dose grid (2/9 sig) + VAE/MNIST CI[−3.34,−2.51]; two model classes/pairs |

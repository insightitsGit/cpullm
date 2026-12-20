# Two routes to superposition, opposite efficiency signatures — and the robustness cost of the fast one

**Status:** Empirical finding (toy model confirmed; real-network check consistent) · **Domain:** AI / mechanistic interpretability
**Date:** 2026-12-20 (rev. 2026-12-20 after reviewer handoff) · **Engine lead:** `superposition_v2 #3/#7` (Frontier)
**Published:** LinkedIn (2026-12-20), with the preprint PDF (`linkedin-post.txt`).

> **Revision note.** An earlier version framed this as a single "double-edge knob." A reviewer
> pressed on two things: (1) are there really *two kinds* of superposition with different
> efficiency signatures, and (2) the statistics leaned on Pearson-over-40-runs and an unstable
> partial correlation. We ran the decisive experiment (a sparsity × width factorial) and
> redid the statistics on rank measures over level-means. Both the title and the claims below
> reflect that revision.

## The hypothesis (engine-surfaced, then tested)
Running the CPU-LLM Frontier node over 130 on-topic arXiv abstracts, the engine bridged two
*separate* literatures: it proposed that **rapid training and adversarial vulnerability
co-occur because both depend on feature superposition.** A novelty search confirmed the two
legs are published independently — superposition → universal power-law training
([2602.01045](https://arxiv.org/abs/2602.01045)); superposition → vulnerability (Elhage 2022
[2209.10652](https://arxiv.org/abs/2209.10652), [2508.17456](https://arxiv.org/abs/2508.17456))
— but that **joint treatment on one axis is "largely missing."** That bridge is the lead; the
experiments below are what we did with it.

## The sharpened claim: superposition is not one knob
Superposition can be induced two ways, and they are **not equivalent**:

- **Input sparsity** (features present rarely) at fixed capacity.
- **Capacity pressure** (narrowing the hidden layer) at fixed input statistics.

Both push a network into a superposed regime. But their **efficiency signatures are
opposite**: sparsity-induced superposition *speeds* training, while capacity-pressure-induced
superposition goes with *slower* training. The robustness cost, meanwhile, is a clean property
of the **sparsity route**. Treating "superposition" as a single efficiency lever hides this.

## Experiment 1 — the sparsity route (Elhage toy model)
Canonical Elhage toy model (`tools/research/open_problems/superposition_double_edge/`):
n=40 features → m=10 hidden (ReLU, tied weights), importance decay 0.9, weighted-MSE
reconstruction. We swept feature **sparsity** S over 8 levels × 5 seeds and measured, on the
*same* models: superposition degree (normalized Gram interference), training speed (steps to
95% loss reduction, `t95`), the fitted loss power-law exponent α, and adversarial vulnerability
(fixed-norm L2 FGM reconstruction-loss increase).

**Statistics (corrected).** We report **Spearman rank correlations over the 8 sparsity
level-means** (n=8), not Pearson over 40 pooled runs, and we have **dropped the
partial-correlation / mediation framing** (it was unstable because α and interference are
collinear). Level-means and ranks are in `output/.../STATS_FIX.json`.

| quantity | S=0 | S=0.99 | direction | Spearman vs sparsity |
|---|---|---|---|---|
| superposition (interference) | 0.01 | **2.39** | ↑ | **+1.00** |
| training speed (−t95) | 859 steps | **314 steps** | ~2.7× faster | **+0.98** |
| power-law exponent α | 1.76 | **0.80** | → universal ≈ 1 | **−1.00** |
| adversarial vulnerability | 0.00 | **0.99** | ↑ sharply | **+1.00** |

So on the sparsity route the two edges are real and monotonic: the same knob that buys
efficiency (faster training, α → the universal ≈ 1 of [2602.01045](https://arxiv.org/abs/2602.01045))
also buys adversarial fragility. We call this **common-cause** — both edges are downstream of
superposition — not mediation; we do not claim fast training *causes* vulnerability.

## Experiment 2 — crossing the two knobs (the decisive test)
We ran a **sparsity × width factorial**: widths m ∈ {5, 10, 20, 40} × sparsities
S ∈ {0, 0.5, 0.9, 0.99} × 3 seeds (48 runs, ~5.5 min CPU). If sparsity and capacity are
different mechanisms, the interaction shows it directly. See `fig_factorial.png`.

**Both knobs induce superposition.** Interference rises with S at every fixed width, *and*
rises as width narrows at every fixed S.

**Their efficiency signatures are opposite** — the sign of Spearman(interference, t95) flips
between the two axes:

| axis | what varies | Spearman(interference, t95) | reading |
|---|---|---|---|
| **sparsity** (within a fixed width) | S | **−0.74, −0.93, −0.82, −0.28** | more superposition → **faster** |
| **capacity** (within a fixed sparsity) | width | **+0.97, +0.91, +0.64, +0.96** | more superposition (narrower) → **slower** |

**The robustness cost belongs to the sparsity route, cleanly.** Within every fixed width,
Spearman(interference, vulnerability) = **+0.94, +0.99, +0.97, +0.83** — adding sparsity makes
the model more vulnerable regardless of width. Across widths the toy's loss-ratio vulnerability
metric is **confounded by clean-loss scale** (it ranges in sign and *explodes* at m=40, where
width ≥ n removes the bottleneck and clean loss → 0), so we make **no cross-width vulnerability
claim from the toy** — that is what Experiment 3 is for.

## Experiment 3 — real network (MNIST), now a *prediction* not a puzzle
We tested on a real classifier (MLP on MNIST, real FGSM attack) using **hidden width** as the
knob — i.e. the **capacity route**. 9 widths × 3 seeds, ~2 min CPU.

- Narrower (more capacity pressure) was **slower** and less accurate — **exactly what
  Experiment 2 predicts for the capacity route** (the slow branch). The earlier version read
  this as the efficiency leg "failing to transfer"; the factorial shows it is the *expected*
  signature of the knob we chose, not a failure.
- The **robustness cost still appeared**: vulnerability rose monotonically as the net narrowed
  (vuln@ε=0.03 0.25→0.46 as H 256→8; superposition→vuln r=+0.69, accuracy-drop metric).

So the two real-network observations are consistent with the two-route picture: no speedup on
the capacity route (predicted), and a robustness cost that shows up on both a toy sparsity
sweep and a real-network capacity sweep.

## Why it matters
"Superposition improves efficiency" is true only for the **sparsity route**. If you induce
superposition by squeezing capacity, you pay in training speed and get no efficiency dividend.
And the fast route is not free: on the sparsity axis, cranking sparsity for cheap
capacity/fast training buys adversarial fragility with it. The practical statement is an
efficiency⟷robustness tradeoff **with a named control variable (input sparsity)** — and a
warning that the sibling knob (capacity) looks similar in its interpretability signature
(interference) but behaves oppositely on efficiency.

## Honesty / scope
- The toy task is reconstruction; vulnerability there is a fixed-norm FGM loss-increase probe.
  Its **cross-width** form is metric-confounded (see Exp. 2), so toy vulnerability claims are
  restricted to the **within-width sparsity sweep**, where they are clean (+0.94…+0.99).
- MNIST is an MLP with a standard FGSM accuracy-drop attack — small scale, no adversarial
  training, not a deep CNN.
- Statistics are rank measures over level-means (n=8 for the sparsity sweep; per-axis Spearman
  over the factorial). No partial-correlation/mediation claim is made.
- Nothing here is promoted to fact. The engine-surfaced hypothesis is **confirmed on the
  sparsity route, bounded on the capacity route**, and that boundary — two routes, opposite
  efficiency signatures — is the finding.

## Artifacts
- Prototype + analysis: `tools/research/open_problems/superposition_double_edge/{toy_sweep,analyze,plot}.py`
- Corrected stats: `stats_fix.py` → `output/.../STATS_FIX.json`
- Factorial: `factorial.py`, `factorial_analyze.py`, `factorial_plot.py` →
  `output/.../{FACTORIAL,FACTORIAL_ANALYSIS}.json`, `fig_factorial.png`
- Real network: `mnist_realnet.py`, `analyze_mnist.py` → `output/.../{MNIST,MNIST_ANALYSIS}.json`, `fig_mnist.png`
- Sparsity-sweep figures: `fig_comovement.png`, `fig_powerlaw.png`, `fig_commoncause.png`
- Provenance of the lead: `output/open_problems/frontier_superposition_v2/frontier_raw.json`;
  ledger `experiments/HYPOTHESIS-LEDGER.md`.

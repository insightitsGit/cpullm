# Superposition is a double-edged knob: faster training ↔ higher adversarial vulnerability

**Status:** Empirical finding (prototype-confirmed; real-network check partial) · **Domain:** AI / mechanistic interpretability
**Date:** 2026-12-20 · **Engine lead:** `superposition_v2 #3/#7` (Frontier)
**Published:** LinkedIn (2026-12-20), with the preprint PDF (`linkedin-post.txt`).

## The hypothesis (engine-surfaced, then validated)
Running the CPU-LLM Frontier node over 130 on-topic arXiv abstracts, the engine bridged
two *separate* literatures: it proposed that **rapid training and adversarial
vulnerability co-occur because both depend on feature superposition.** A novelty search
confirmed the two legs are published independently — superposition → universal power-law
training ([2602.01045](https://arxiv.org/abs/2602.01045)); superposition → vulnerability
(Elhage 2022 [2209.10652](https://arxiv.org/abs/2209.10652),
[2508.17456](https://arxiv.org/abs/2508.17456)) — but that **joint treatment on one axis
is "largely missing."** That bridge is the contribution.

## The prototype
Canonical Elhage toy model of superposition (`tools/research/open_problems/superposition_double_edge/`):
n=40 features → m=10 hidden (ReLU, tied weights), importance decay 0.9, weighted-MSE
reconstruction. We swept feature **sparsity** S ∈ {0 … 0.99} × 5 seeds (40 runs, ~4.5 min
CPU) and measured, on the *same* models: superposition degree (normalized Gram
interference), training speed (steps to 95% loss reduction, `t95`) and the fitted loss
power-law exponent α, and adversarial vulnerability (fixed-norm L2 FGM reconstruction-loss
increase).

## Result — one knob, two edges
As sparsity rises (S = 0 → 0.99):

| quantity | S=0 | S=0.99 | direction |
|---|---|---|---|
| superposition (interference) | 0.01 | **2.39** | ↑ |
| training speed (t95, steps) | 859 | **313** | **2.7× faster** |
| power-law exponent α | 1.76 | **0.80** | → universal ≈ 1 |
| adversarial vulnerability | 0.00 | **0.99** | ↑ sharply |

**Correlations (40 runs):** sparsity → superposition r=+0.86; superposition → faster
training r(t95)=−0.77, r(α)=−0.85; superposition → vulnerability r=+0.85.

**Common-cause, stated honestly.** The direct training-speed ↔ vulnerability association
is only modest (r≈0.53) and does **not** survive partialling out superposition (the
partial is unstable/flips because α and interference are collinear, |r|≈0.85). So this is
a **common-cause** result — both edges are downstream of the same superposition knob — not
a claim that fast training *causes* vulnerability. We do not overstate it as mediation.

## Why it matters
Superposition is usually sold as pure efficiency (it is how a network packs more features
than neurons, and here it both speeds training and drives α toward the universal ≈1 of
[2602.01045](https://arxiv.org/abs/2602.01045)). This prototype shows the **same lever**
that buys that efficiency also buys adversarial fragility. You cannot crank sparsity for
cheap capacity/fast training without paying in robustness — an efficiency⟷robustness
tradeoff with a single, measurable control variable.

## Real-network validation (MNIST) — partial, and honest about it

We tested the toy prediction on a real classifier (MLP on MNIST, real FGSM attack), using
**hidden width** as the superposition knob (the canonical capacity-pressure inducer:
narrower layer ⇒ more features per neuron ⇒ more superposition). 9 widths × 3 seeds =
27 runs, ~2 min CPU. Result splits cleanly:

| leg of the toy double-edge | real-network outcome |
|---|---|
| more superposition → **more adversarial vulnerability** | ✅ **transfers** — narrower nets are monotonically more vulnerable (vuln@ε=0.03 rises 0.25→0.46 as H 256→8; superposition→vuln r=+0.69) |
| more superposition → **faster training** | ❌ **does not transfer / reverses** — here narrower is *slower* (t95 up) and *less accurate* (superposition→clean-acc r=−0.98) |
| the two move *together* (a tradeoff) | ❌ under width, speed↔vulnerability r=**−0.84** (toy was +0.53): faster nets are *less* vulnerable, not more |

**What this means.** The **safety-relevant half — superposition's adversarial-robustness
cost — generalizes** to a real classifier under a real attack. But the clean single-knob
*double-edge* (gain efficiency, pay robustness) is **specific to the toy model's
input-sparsity mechanism**; when superposition is instead induced by capacity pressure,
wider is simply better on every axis (faster, more accurate, more robust), so there is no
tradeoff. In real networks superposition is entangled with capacity and task difficulty,
so the toy's isolated knob does not exist off-the-shelf. This is exactly the kind of
scope boundary a prototype is supposed to find.

Artifacts: `tools/.../superposition_double_edge/{mnist_realnet,analyze_mnist}.py`;
`output/.../superposition_double_edge/{MNIST,MNIST_ANALYSIS}.json`; `fig_mnist.png`.

## Honesty / scope
The toy result (reconstruction task) is a confirmed *mechanism in the toy setting*. The
MNIST check shows its robustness leg transfers to a real classifier but its efficiency
leg and the joint-tradeoff framing do not. Vulnerability is an input-space FGSM probe;
the attack, data, and architecture are standard but small-scale (MLP, not a deep CNN; no
adversarial training). Nothing here is promoted to fact; the engine-surfaced hypothesis is
partially confirmed and partially bounded, and that boundary is the finding.

## Artifacts
- Prototype + analysis: `tools/research/open_problems/superposition_double_edge/{toy_sweep,analyze,plot}.py`
- Data: `output/open_problems/superposition_double_edge/{SWEEP,ANALYSIS}.json`
- Figures: `fig_comovement.png`, `fig_powerlaw.png`, `fig_commoncause.png`
- Provenance of the lead: `output/open_problems/frontier_superposition_v2/frontier_raw.json`;
  ledger `experiments/HYPOTHESIS-LEDGER.md`.

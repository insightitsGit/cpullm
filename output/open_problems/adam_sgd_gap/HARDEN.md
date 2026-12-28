# HARDEN — Discovery #12 (Adam vs SGD gap): stress tests

**Status: UNVERIFIED_HYPOTHESIS.** Strong confirmation across all three tests.

Core claim: the Adam–SGD gap is a tunable consequence of adaptivity, **mediated by the solution norm**; the
optimizer label is a bystander once the selected norm is fixed.

## H1 — real MNIST network (CONFIRMS on a real net)
A real MLP on MNIST in a small-sample + 15%-label-noise regime (which produces a genuine gap). Sweeping the
adaptivity dial a: test accuracy falls 0.876 (SGD) → 0.793 (Adam) while the weight norm climbs 12.1 → 165.8, and
across all runs **corr(test error, ‖w‖) = +0.94**. The norm-mediation collapse is not an artifact of the
synthetic problems — it holds on a real network.

## H2 — norm-matching (the falsifiable test) (CONFIRMS)
If the solution norm is the mediator, explicitly controlling Adam's norm should move its test error to SGD's.
Adding an explicit L2 penalty to full Adam and sweeping it: norm 3.11 → 1.63 and **test MSE 2.92 → 0.307**, which
**matches the SGD reference (0.303)** — the gap closes. (Over-penalizing past the SGD norm raises test error
again: 0.317, 0.342, 0.427, 0.670 — the optimum is where Adam's norm equals SGD's.) This is the decisive
confirmation: control the mediator, close the gap. It also explains why the discovery's *decoupled* weight decay
(AdamW) barely moved the norm, whereas a loss-coupled L2 penalty shrinks it effectively.

## H3 — mini-batch robustness (CONFIRMS)
The main result used full-batch gradients. Repeating the adaptivity dial with stochastic mini-batch gradients
(batch 16): test MSE rises 0.048 → 0.735 as a goes 0 → 1, with the norm rising 1.87 → 2.86 and
**corr(test MSE, ‖w‖) = +1.00**. The collapse survives mini-batch noise.

## Verdict
All three stress tests confirm the discovery. The norm-mediation holds on a **real MNIST network** (H1) and under
**mini-batch noise** (H3), and the falsifiable **norm-matching** test closes the gap by controlling the mediator
(H2). The surviving statement is strong: generalization is governed by the solution norm the
optimizer×regularizer pair selects; adaptivity inflates that norm, and anything that controls it (reduced
adaptivity, or an explicit norm penalty) closes the Adam–SGD gap.

Files: `adam_harden.py`, `adam_harden_plot.py`, `ADAM_HARDEN.json`, `fig_adam_harden.png`.

# Adam vs SGD: is the generalization gap real? (tunable consequence of adaptivity, mediated by solution norm)

**Discovery #12** — Amin Parva, Independent Researcher. Status: **UNVERIFIED_HYPOTHESIS** (minimal models; not a
claim about any deployed optimizer/network).

## The debate
- **Wilson et al. (2017):** the gap is real — adaptive methods pick worse-generalizing solutions.
- **Choi et al. (2019) / tuning camp:** tune Adam and the gap largely vanishes (artifact).
- **AdamW (Loshchilov & Hutter 2019):** part of it is weight-decay coupling; decoupling helps.

## The reconciliation
A single **adaptivity dial** `a` (a=0 → momentum SGD, a=1 → Adam, otherwise identical), with LR auto-picked so
every model interpolates:
- The gap is a **smooth function of adaptivity** (linear: test MSE 0.30→2.92 as a: 0→1; norm 1.64→3.11).
- **Test error collapses onto the solution norm** — r=+0.99 (linear), +1.00 (MLP) — regardless of optimizer label.
- The gap is **real but tunable**; **weight decay (AdamW) is a real but blunt** lever on the norm.

Reframing: stop asking "which optimizer generalizes better" and ask "which solution norm does my
optimizer×regularizer pair select" — that is what moves test error.

## Files
- `adam-vs-sgd-is-the-gap-real.pdf` / `.html` — the article (3pp).
- `fig_adam.png` — 3-panel figure (linear dial · MLP dial · norm collapse).
- Code: `tools/research/open_problems/adam_sgd_gap/` (adam_sim.py, adam_plot.py).
- Data: `output/open_problems/adam_sgd_gap/` — ADAM.json; SCAN.md + FINDING.md alongside.

## Reproduce
```
python tools/research/open_problems/adam_sgd_gap/adam_sim.py
python tools/research/open_problems/adam_sgd_gap/adam_plot.py
```

## Honest scope
Two minimal models (linear regression, small MLP), full-batch, synthetic nuisance features chosen to expose
adaptivity's cost. Correlational collapse within a controlled ensemble, not causal proof. Wilson/AdamW/Choi are
prior art; the contribution is the adaptivity dial + norm-mediation collapse.

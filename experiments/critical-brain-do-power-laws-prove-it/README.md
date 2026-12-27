# The critical brain: do power-law avalanches prove it? (the scaling battery, with controls, does)

**Discovery #14** — Amin Parva, Independent Researcher. Status: **UNVERIFIED_HYPOTHESIS** (toy generative
models; not a claim about any neural recording).

## The debate
- **Critical-brain defenders (Beggs & Plenz; Fontenele et al.):** power-law avalanches + scaling show cortex is
  near criticality.
- **Touboul & Destexhe:** power laws arise from non-critical stochastic surrogates too → exponents insufficient;
  proposed the scaling relation γ=(α−1)/(τ−1) as a stronger test.
- **Destexhe & Touboul (2020):** the scaling test was applied *without non-critical controls*, so it was never
  shown to actually discriminate.

## The reconciliation (the missing control)
Run the full battery (exponents + scaling relation + shape collapse) on a critical branching process, a
subcritical one, and a stochastic mimic (independent power laws):
- **Exponents don't separate them** — all give τ≈1.5–1.7, α≈1.8–2.1.
- **The scaling relation catches the mimic** — γ_measured≈0 vs predicted 1.8 (110% mismatch) while critical
  passes (13%).
- **Shape collapse agrees** — ~3× larger residual for the mimic.
- Honest limit: the near-critical subcritical process (m=0.9) passes — the test separates critical-vs-acritical,
  not fine distance-to-criticality.

Resolution: criticality is falsifiable, but report the scaling battery **with matched non-critical controls**,
not exponents alone.

## Files
- `critical-brain-do-power-laws-prove-it.pdf` / `.html` — article (3pp).
- `fig_cb.png` — 3-panel figure (size distributions · scaling relation · discriminators).
- Code: `tools/research/open_problems/critical_brain/` (cb_sim.py, cb_plot.py).
- Data: `output/open_problems/critical_brain/` — CB.json; SCAN.md + FINDING.md alongside.

## Reproduce
```
python tools/research/open_problems/critical_brain/cb_sim.py
python tools/research/open_problems/critical_brain/cb_plot.py
```

## Honest scope
Toy generators (not neural data), finite avalanche ranges, one subcritical setting, MLE exponents. Shows the
battery *can* separate a stochastic surrogate from criticality — not that any dataset is/isn't critical.
Touboul–Destexhe / Friedman / Sethna are prior art; the contribution is the explicit non-critical control.

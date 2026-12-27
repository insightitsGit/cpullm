# SCAN — Discovery #14: Critical brain — do power-law avalanches prove criticality?

**Status: UNVERIFIED_HYPOTHESIS** (toy generative models; not a claim about any real neural recording).

## The debate
- **Critical brain hypothesis (Beggs & Plenz 2003; Fontenele et al. 2019):** cortex operates near a critical
  point; evidence = power-law avalanche size/duration distributions, scaling relations, and avalanche-shape
  collapse borrowed from crackling-noise physics (Sethna; Friedman et al. 2012).
- **Touboul & Destexhe (2010, 2017):** power-law statistics appear even in **independent stochastic surrogates**
  with no critical dynamics — so power-law exponents **cannot by themselves** establish criticality. They
  proposed the **mean-size-vs-duration scaling relation** γ = (α−1)/(τ−1) as a stronger criterion.
- **Destexhe & Touboul (2020):** critique that studies applying that test **lacked non-critical controls** — all
  tested systems "passed", so it was never shown the test actually *distinguishes* critical from non-critical.

## The gap (and the novel contribution)
Nobody ran the discriminating battery (**scaling relation + shape collapse**) on **matched non-critical
controls** to demonstrate it separates them. We build exactly that control: apply the full battery to
(A) a genuinely critical branching process, (B) a subcritical process, and (C) a stochastic power-law mimic
(independent surrogate à la Touboul–Destexhe), and measure whether the test discriminates.

**Hypothesis (the reconciliation):** both camps are right about their own claim. Power-law exponents alone do
NOT separate the three (all look "power-law"), so Touboul–Destexhe are correct that exponents are insufficient.
But the **scaling relation γ = (α−1)/(τ−1) plus shape collapse DO separate** true criticality from the
stochastic mimic — so criticality is a falsifiable, testable claim (defenders correct), provided one reports the
scaling collapse *with non-critical controls*. The resolution is methodological: always publish the scaling
relation and shape collapse against a matched non-critical control, not τ and α alone.

## Simulable design
- **A. Critical branching process** (mean offspring m=1): avalanche size S, duration T, temporal profile s(t).
  Expect P(S)~S^−τ (τ≈1.5), P(T)~T^−α (α≈2), ⟨S|T⟩~T^γ with γ≈(α−1)/(τ−1)≈2, and shapes collapsing.
- **B. Subcritical** (m≈0.90): cutoffs; the scaling relation and shape collapse should degrade.
- **C. Stochastic mimic:** draw S and T from independent power laws (no dynamical link), random temporal
  profiles. A naive power-law fit "passes", but γ_measured (≈flat) ≠ γ_predicted, and shapes do not collapse.
- Metrics per condition: τ, α (MLE); γ_measured (regression of log⟨S|T⟩ on log T); γ_predicted = (α−1)/(τ−1);
  mismatch Δγ; shape-collapse residual.

## Engine role
Per the documented engine audit, the lead is reasoning + simulation + web novelty check; the engine is a
coverage scaffold on this methodology literature.

# GPT-10 Topic 8 — Synthetic-data rare-event degradation — GATE 1 (prior-art): CORE DECLINE, residue w/ competitor

**Candidate H:** under recursive synthetic-data training, rare-event/tail information degrades
measurably BEFORE the aggregate benchmark metric moves — a crossover with quantifiable lead time
that scales with synthetic ratio / selection bias / tail mass.

## Prior-art (date 2026-12-29)
Base claim established -> assignment explicitly warned against rediscovering it.
- Shumailov et al. (Nature 2024) two-stage model: early collapse loses tail info first; overall
  performance can even look like it improves during that stage.
- Dohmatob et al. "A Tale of Tails" (ICML 2024): scaling laws under generated data.
- Many secondary sources: "flat average + falling tail = early-collapse signature" (practitioner
  framing, not validated).

## Residue IS flagged open, but has a direct competitor
Both searches: *no study directly tests tail-loss as a leading indicator with MEASURED LEAD TIME
before a headline drop.* Direct competitor:
- **arXiv:2611.30897** "Predicting Rare-Mode Collapse in Recursive Generative Training from
  Single-Generation Calibration" (Nov 2026) — forecasts P(coverage of a core subset falls below
  a set fraction over a finite horizon). A lead-time/forecasting formulation. Need to check
  whether it already measures the lead-time DEPENDENCE on knobs, or only single-gen forecasting.

## Verdict: CORE CONVERGENT -> decline the core.
Residue (measured crossover lead-time + its scaling with synthetic-ratio/selection-bias/tail-mass)
is CPU-simulatable (reuse VAE/MNIST collapse infra, or a Gaussian-mixture recursive-KDE toy).
Ceiling T2. Convergent-risk HIGH vs 2611.30897 -> focused novelty check against that paper
required before committing.

Decision: hold residue; run head-to-head competitor read (this + CIF for Topic 7), then decide.

## Competitor head-to-head (2611.30897 full abstract) -> RESIDUE DECLINED
2611.30897 already: (a) models recursive training that "preserves sample counts in a rare region
while silently eroding its characteristic core" (= rare-event-first), (b) forecasts
multi-generation collapse probabilities with calibration-error + boundary bounds, and crucially
(c) **maps it across real-data quotas, rare prevalences, and feedback perturbations** — the exact
synthetic-ratio / tail-mass / selection knobs our residue proposed — over a 2,178-setting
benchmark, plus Fashion-MNIST latent flow-matching chains. Our proposed lead-time/crossover
characterization would be a cruder subset of this. **DECLINE residue (covered by competitor).**

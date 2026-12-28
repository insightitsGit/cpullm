# Novelty check — Discoveries #11–#14 vs the literature

Honest assessment of whether each finding is a *novel* contribution or a *reproduction* of known work.
Method: targeted literature search for the closest prior art on each specific claim. Verdict: **none of the four
clears the novelty bar for a new scientific paper; all substantially reproduce established (often landmark) results.**

| # | Claim | Closest prior art | Verdict |
|---|---|---|---|
| 11 | BN helps via conditioning / larger stable LR, not ICS; noisy-BN keeps the benefit | Santurkar et al. 2018 (same noise-injection ICS experiment; smoothing not ICS); Bjorck et al. 2018 (larger LR is the mechanism) | **LOW** — reproduces two landmark papers |
| 12 | Adam–SGD gap mediated by solution norm; norm-matching closes it | Wilson et al. 2017; ND-Adam 2017 (norm-controls Adam directly); LAWN; tailored-Adam weight-decay work. Closing known to be partial | **LOW** — overlaps norm-control literature; our own CNN test found no gap |
| 13 | Winning ticket is mostly mask; init helps via sign; magnitude ≈0 | Zhou et al. 2019 "Deconstructing Lottery Tickets: Zeros, Signs, and the Supermask" (sign suffices; masking≈training; tested FC+conv) | **LOW–MODERATE** — recovers Zhou; MLP-vs-CNN sign contrast is a thin possible wrinkle |
| 14 | Scaling relation + shape collapse discriminate true criticality from non-critical power-law mimics | Touboul & Destexhe 2010/2017 (non-critical dynamics make power laws; scaling relation fails for them — already the discriminator); active contested debate (Destexhe–Touboul 2021) | **LOW–MODERATE** — inside a well-developed, unresolved debate, not a gap |

## What this means
- The CPU-LLM + reasoning + simulation pipeline works well as a **replication / honest-verification** tool: it
  re-derived famous results from minimal models and bounded them honestly under hardening and a real-CNN test.
- As **novel discoveries**, these four do not stand — they rediscover known results. Better to know now, before
  investing compute in scaling any of them to a conference-grade paper.

## Constructive directions
1. **Reframe as replication studies.** "Reproducing four landmark ML/neuroscience results from minimal models with a
   unified honest method" is a legitimate, useful artifact (education/benchmarking), just not a *discovery* paper.
2. **Hunt novelty where the field is thinner.** Point the method at less-saturated questions (interactions between
   two established effects, under-studied regimes, or cross-domain joins) where a genuine gap is more likely — and
   run this same novelty check *first*, before prototyping, as a standing gate.
3. **Salvage the one possibly-new wrinkle** only if a deeper search confirms it is unaddressed (e.g. the per-
   architecture sign-vs-magnitude transfer in #13) — low expected payoff.

Primary references: Santurkar 2018 (arXiv:1805.11604); Bjorck 2018 (arXiv:1806.02375); Wilson 2017
(arXiv:1705.08292); ND-Adam (arXiv:1709.04546); Zhou 2019 (arXiv:1905.01067); Touboul & Destexhe 2010
(PLoS ONE) and 2017; Destexhe & Touboul 2021 (eNeuro).

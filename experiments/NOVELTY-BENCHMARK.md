# Novelty benchmark — tiered catalog of every article (v1, 2026-12-29)

The permanent evaluation dataset (pipeline v2, gate 6). One row per article: the KIND of novelty
claimed, the closest verified prior art, the exact delta, the assigned tier (T0–T5), whether it was
validated on a real system, and reproduction status. This is both the honest back-catalog label AND
the seed data for evaluating whether the engine tells *new* from *rediscovered*.

Tier legend: T0 discovery · T1 reproduction/boundary · T2 diagnostic · T3 scoped prototype ·
T4 hypothesis · T5 convergent confirmation. KIND: mechanism / theorem / measurement / result / application.

## AI / ML
| id | Article | KIND | Closest verified prior art | Exact delta (what's actually new) | Tier | Real-system? | Reproduction |
|---|---|---|---|---|---|---|---|
| A1 | Grokking × Muon misalignment | result | Muon-grokking 2504.16041; misalignment acct.; optimizer-sensitivity 2  | the *interaction* (Muon's edge depends on misalignment), separated from the main effect | **T3** | No (MLP only) | reproduced, multi-seed, 2 moduli |
| A1b | …plasticity discriminator §5.3 | result | Lyle 2507.20057 (owns ELR thesis + RL rewarm) | grokking-specific ELR-vs-rank head-to-head | **T5** | No | 3 depletion regimes |
| A2 | Superposition double-edge | mechanism | Stevinson 2510.11709 (ICML26); Gorton–Lewis 2508.17456 | input-sparsity drives BOTH speed & vulnerability; does NOT transfer to capacity route | **T3** | MNIST | reproduced toy+MNIST |
| A3 | Flat minima & generalization | measurement | Dinh 2017; ASAM Kwon 2021 | imbalance gauge reconciling SAM vs Dinh | **T2/T3** | MNIST | reproduced |
| A4 | BatchNorm: ICS vs conditioning | result | Santurkar 2018 (same experiment) | — (conditioning lever did NOT separate on CNN) | **T1** | CNN | reproduced; null on the lever |
| A5 | Adam vs SGD gap | result | Wilson 2017; ND-Adam | gap is regime-dependent; ABSENT in the CNN regime | **T1** | CNN | reproduced; boundary |
| A6 | Lottery ticket: mask or numbers | result | Zhou 2019 "Deconstructing" | mask dominates on a CNN; sign-init does NOT transfer | **T1** | CNN | reproduced |
| A7 | ICL = gradient descent? | measurement | Akyürek 2022; anisotropic-cov spectral 2409.15582, 2503.12734 | eigendirection fingerprint — **needs head-to-head vs these before any claim** | **T2 (prov.)** | real-LLM probe (inconclusive) | partial |
| A8 | Emergent abilities mirage | measurement | Schaeffer 2023 (metric-switch IS the diagnostic) | two-measurement restatement | **T1** | No | reproduced |
| A9 | Reasoning collapse diagnostic | measurement | TokenCliff EMNLP26 ("budget elasticity"); Apple 2506.06941 | 2-D combo (elasticity × perturbation × identifiability) — term pre-empted | **T2** | GPT-4o-mini, small-n | prototype |
| A10 | RL sharpening vs expansion | theorem | Yue 2504.13837 | minimal model + crossover-budget formalization | **T4** | No (model only) | model only |
| A11 | Model collapse knife-edge | theorem | Turgeman–Tirer 2611.00259; Barzilai–Shamir 2505.19046 | — (theorem pre-empted); VAE/MNIST bias-threshold is the survivable bit | **T1** | VAE/MNIST | reproduced; theorem withdrawn |
| A12 | Critical brain: power laws | result | Touboul–Destexhe 2010/2017 | restatement; **not empirically tested** | **T1** | No | not tested |
| A13 | Tsetlin label-noise | measurement | Drop Clause 2105.14506; TM design (1804.01508) | quantified T×noise & clauses×s maps (directions known) | **T5** | reference TM | reproduced factorial |

## Ecology / epidemiology / AMR
| id | Article | KIND | Closest prior | Exact delta | Tier | Real-system? | Reproduction |
|---|---|---|---|---|---|---|---|
| E1 | Epidemic behavioral synergy | result | awareness-rewiring, Chin.Phys.B 2021 | compound/antagonize framing | **T3** | ABM sim | reproduced |
| E2 | Collateral-sensitivity cycling | result | PMC9778841 | benefit is resistance steering, not CS | **T1** | ODE/sim | reproduced |
| E3 | Metacommunity stability | result | Am. Nat. 2024 | patch count > connectivity | **T1** | sim | reproduced |

## Biomedical
| id | Article | KIND | Closest prior | Exact delta | Tier | Real-system? | Reproduction |
|---|---|---|---|---|---|---|---|
| B1 | NFAT5 salt×glucose → VSMC senescence | mechanism | NFAT5 osmotic TF lit; salt arm now pub. 2026 (PMID 42248278) | the salt×glucose *convergence* on NFAT5 in VSMC senescence | **T4** | No (wet-lab) | hypothesis only |

## Roll-up
- **T0 (discovery):** 0.  **T1 (reproduction/boundary, incl. informative nulls):** 7.
  **T2 (diagnostic):** 3–4.  **T3 (scoped prototype):** 3.  **T4 (hypothesis):** 2.  **T5 (convergent):** 2.
- **Validated on a real system:** 8 of 18 rows.
- **Most defensible to develop toward T0:** A1 (grokking interaction) via transformer+direct geometry;
  A9 (reasoning diagnostic) via multi-model; B1 (NFAT5) as a hypothesis paper.
- **This table is the baseline** against which the engine's novelty-screening precision is measured.

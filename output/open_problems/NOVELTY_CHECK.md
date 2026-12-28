# Novelty check — all 16 articles vs the literature

Honest assessment of whether each finding is a *novel* contribution or a *reproduction* of known work.
Method: targeted literature search for the closest prior art on each specific claim (one-two searches per article).

**Headline verdict: 15 of 16 land on LOW or LOW–MODERATE novelty — they reproduce, or add a thin framing wrinkle
to, results that are already published (often by landmark or very recent papers). The one exception is the
biomedical NFAT5 hypothesis (MODERATE), which appears to sit on a genuine, untested mechanistic gap.**

## AI / ML topics (all heavily saturated areas)

| Article | Claim | Closest prior art | Novelty |
|---|---|---|---|
| #11 BatchNorm | conditioning / larger LR, not ICS | Santurkar 2018 (same noise/ICS experiment); Bjorck 2018 | **LOW** |
| #12 Adam vs SGD | norm mediates gap; matching closes it | Wilson 2017; ND-Adam 2017; norm-control lit (LAWN) | **LOW** |
| #13 Lottery ticket | mask dominates; init via sign | Zhou 2019 "Deconstructing Lottery Tickets" | **LOW–MOD** |
| #10 Flat minima | imbalance is the gauge reconciling SAM & Dinh | Dinh 2017; Kwon 2021 ASAM; Andriushchenko 2023 | **LOW** |
| #9 ICL = GD? | per-eigendirection fingerprint separates GD/ridge | Akyürek 2022 (1-layer≈GD, 2-4≈ridge, 8+≈OLS) | **LOW–MOD** |
| #8 Emergent abilities | two measurements separate real vs mirage | Schaeffer 2023 (metric-switch *is* the diagnostic) | **LOW** |
| #7 Reasoning collapse | 2-D test: genuine vs token-budget artifact | Apple "Illusion of Thinking" 2025 + its rebuttal | **LOW–MOD** |
| #6 RL sharpen/expand | both — a phase boundary says which | Yue 2504.13837 + curriculum-RL 2606.22317 | **LOW–MOD** |
| Superposition double-edge | fast route trades training speed for robustness | Gorton–Lewis 2508.17456; 2510.11709 (active) | **LOW–MOD** |
| Grokking × Muon | optimizer × misalignment interaction | "Muon Accelerates Grokking" 2504.16041 | **LOW–MOD** |

## Ecology / epidemiology / AMR

| Article | Claim | Closest prior art | Novelty |
|---|---|---|---|
| #2 Epidemic synergy | awareness × rewiring compound/antagonize | awareness-dependent rewiring, Chin. Phys. B 2021 | **LOW–MOD** |
| #3 CS cycling | benefit is resistance steering, not CS | "Cycling Affects Resistance Independently of CS" PMC9778841 | **LOW** |
| #4 Metacommunity | patch count, not connectivity, stabilizes | Am. Nat. 2024 "Insensitive to Dispersal Connectivity" | **LOW** |
| #5 Model collapse | knife-edge at zero real data | Gerstgrasser 2024; "Sharp Criterion" arXiv 2611.00259 | **LOW** |

## Biomedical

| Article | Claim | Closest prior art | Novelty |
|---|---|---|---|
| NFAT5 hub | sodium + hyperglycemia converge on NFAT5 to compound VSMC senescence | NFAT5 known osmotic TF, active in VSMC/atherosclerosis & by hyperglycemia — but **no study tests NFAT5 in VSMC *senescence*, nor a combined salt+glucose model** | **MODERATE** (genuine gap; confirm with deeper search) |

## Why the pattern looks like this
The AI/ML and hot-topic science leads are **the most-studied questions on earth right now** — grokking, superposition,
ICL, RL reasoning, emergence, BatchNorm, lottery tickets. Any clean minimal-model result in those areas has almost
certainly been published, often within the last 18 months. The engine keeps landing on *salient* topics, and salience
correlates with saturation. The one lead on a genuine gap is the **biomedical mechanistic convergence** (NFAT5) —
precisely the kind of cross-literature join (two stressors → one shared hub → a specific phenotype) that is
under-explored because it requires connecting separate literatures, not re-deriving one famous effect.

## Strategic implications
1. **Make novelty a pre-prototype GATE** (step 0), not a post-hoc check — kill saturated leads before building.
2. **Steer the engine toward cross-literature mechanistic joins** (biomed, under-studied interactions), where its
   retrieval-and-connect strength matches where real gaps live — away from saturated single-phenomenon ML topics.
3. **The NFAT5 lead is the one worth a deeper novelty pass** and, if it holds, a proper hypothesis/perspective write-up
   with a concrete wet-lab test plan (it can never be *verified* here, but a well-posed, genuinely novel hypothesis is
   a legitimate output).

Primary references: Santurkar 2018 (1805.11604); Bjorck 2018 (1806.02375); Wilson 2017 (1705.08292); ND-Adam
(1709.04546); Zhou 2019 (1905.01067); Dinh 2017 (1703.04933); Kwon 2021 ASAM; Akyürek 2022 (2211.15661); Schaeffer
2023 (2304.15004); Apple 2506.06941; Yue 2504.13837; Gorton–Lewis 2508.17456; "Muon Accelerates Grokking" 2504.16041;
Gross 2006; Imamovic–Sommer 2013 + PMC9778841; Am. Nat. 2024 (10.1086/729601); Gerstgrasser 2024 (2404.01413);
Touboul–Destexhe 2010/2017.

# Branch audit — real results, one by one (2026-12-29)

Honest verification of every discovery/experiment on `claude/discovery-method-spec-17977756104102`.
"Real result" = what the committed receipt actually shows (including nulls and reversals). "Tested?"
= whether it got an empirical check beyond the toy sim (real net / real data / reference impl).
"Novelty" = verdict after the novelty gate. "Post as novel?" = would it clear the posting gate.

## AI / ML discoveries

| # | Work | Core claim | Real result (receipt) | Tested? | Novelty | Post as novel? |
|---|---|---|---|---|---|---|
| 1 | **Grokking × Muon misalignment** | optimizer × misalignment interaction | **CONFIRMED**: AdamW slowed 12.2× by misalignment vs Muon 4.3×, non-overlapping CIs; robust across wd & p=71/97 | toy, multi-seed, robustness sweep | LOW–MOD (interaction is the wrinkle; 2504.16041 owns optimizer-alone) | No — our strongest *original*, but not clean-novel |
| 1b | **…+ plasticity discriminator (§5.3)** | ELR vs effective-rank gates grokking | ELR re-warm fully rescues; rank-reset ~half (v1/v2/v3) | toy, 3 regimes | **CONVERGENT** (Lyle 2507.20057 owns the thesis) | No — corroboration |
| 2 | **Superposition double-edge** | superposition trades training speed for robustness | reproduced in toy + MNIST (sparsity×width) | **MNIST** | LOW–MOD (Gorton–Lewis 2508.17456) | No |
| 3 | **Flat minima & generalization** | imbalance gauge reconciles SAM/Dinh | shown in toy + MNIST | **MNIST** | LOW (Dinh 2017; ASAM) | No |
| 4 | **BatchNorm: ICS vs conditioning** | conditioning/larger-LR, not ICS | BN ~2× faster on CNN, **but conditioning lever did NOT separate on CNN** (honest partial) | **CNN/F-MNIST** | LOW (Santurkar 2018) | No |
| 5 | **Adam vs SGD gap** | norm mediates gap; matching closes it | **gap ABSENT in the CNN regime** (regime-dependent); L2 didn't close | **CNN/F-MNIST** | LOW (Wilson 2017) | No |
| 6 | **Lottery ticket: mask or numbers** | mask dominates; sign matters | **mask +0.145 dominates (robust)**; sign does NOT transfer to CNN | **CNN/F-MNIST** | LOW–MOD (Zhou 2019) | No |
| 7 | **ICL = gradient descent?** | per-eigendirection fingerprint separates GD/ridge/OLS | shown in toy + a real-LLM probe | real-LLM probe | LOW–MOD (Akyürek 2022) | No |
| 8 | **Emergent abilities: mirage?** | two measurements separate real vs mirage | diagnostic reproduced | toy | LOW (Schaeffer 2023) | No |
| 9 | **Reasoning collapse diagnostic** | 2-D test: genuine vs token-budget | diagnostic reproduced | toy | LOW–MOD (Apple 2025 + rebuttal) | No |
| 10 | **RL: sharpening vs expansion** | both; a phase boundary says which | boundary shown in toy | toy | LOW–MOD (Yue 2504.13837) | No |
| 11 | **Model collapse knife-edge** | knife-edge at zero real data | **reproduced on a real VAE/MNIST** | **VAE/MNIST** | LOW (Gerstgrasser 2024) | No |
| 12 | **Critical brain: power laws** | power laws don't prove criticality | argued; **NOT empirically tested** (needs recordings) | No | LOW (Touboul–Destexhe) | No |
| 13 | **Tsetlin label-noise sensitivity** | T×noise, clauses×s interactions | **FACTORIAL RUN**: vote-margin T dominates; more clauses = LESS robust; higher s = more robust; error~1/s partial | **reference TM, digits** | **CONVERGENT** + novel quantification (Drop Clause + design intent) | No — quantification, not discovery |

## Ecology / epidemiology / AMR

| # | Work | Core claim | Real result | Tested? | Novelty | Post? |
|---|---|---|---|---|---|---|
| 14 | **Epidemic behavioral synergy** | awareness × rewiring compound/antagonize | shown in agent-based sim | ABM sim | LOW–MOD (Chin. Phys. B 2021) | No |
| 15 | **Collateral-sensitivity cycling** | benefit is resistance steering, not CS | shown in sim | sim | LOW (PMC9778841) | No |
| 16 | **Metacommunity stability** | patch count, not connectivity, stabilizes | shown in sim | sim | LOW (Am. Nat. 2024) | No |

## Biomedical

| # | Work | Core claim | Real result | Tested? | Novelty | Post? |
|---|---|---|---|---|---|---|
| 17 | **NFAT5 salt×glucose → VSMC senescence** | two stressors converge on NFAT5 to compound senescence | hypothesis only (no sim possible) | No (wet-lab) | **NARROW** — salt arm published 2026 (PubMed 42248278); only the salt×glucose *convergence* remains open | Only as a hypothesis-for-experts |

## Method / tooling deliverables (real, and arguably the most valuable)

| Work | What it is | Status |
|---|---|---|
| **Open-problem harvester** | arXiv-API tool mining author-certified open problems (listing/scan/futurework) | **Works**; re-derived the Tsetlin lead from source; now required Step 0.5 |
| **Novelty gate (A + B)** | hard pre-prototype & pre-posting novelty checks | In protocol; caught every convergent lead above |
| **Discovery protocol / combined method** | the SEARCH→GATE→PROTOTYPE→HARDEN→GATE pipeline | Documented, iterated with each lesson |
| **Reservoir-computing scan** | quiet-field candidate | **Gate-A FAIL** (Dambre 2012 conserved capacity) — correctly killed before building |

## Cross-check vs an external (GPT) audit — 2026-12-29

An independent LLM audit of 6 of these papers was run. **It converges with this ledger on the
headline** (reproductions/extensions; narrow the claims; none is a clean discovery). Its four
load-bearing prior-art citations were all verified as real papers:
- **Model collapse** → Turgeman & Tirer (arXiv:2611.00259) + Barzilai–Shamir (arXiv:2505.19046,
  NeurIPS 2025). The first is the paper this ledger *already* cited; confirms **LOW**. (Withdraw any
  "independent Gaussian knife-edge theorem" framing — reposition around bias/finite-capacity thresholds.)
- **Superposition** → Stevinson et al. (arXiv:2510.11709, ICML 2026). Already cited here; confirms
  **LOW–MOD**. Our scoped bit (input-sparsity drives both speed & vulnerability, and does NOT transfer
  to the capacity route) stands as a prototype limit, not a law.
- **Reasoning collapse** → **TokenCliff (EMNLP 2026, 2026.emnlp-main.410) defines "budget elasticity"**
  — a hit this ledger MISSED. The budget-elasticity term/idea is pre-empted; only the 2-D combo
  (elasticity × perturbation sensitivity × explicit identifiability) is distinctive. **Revised ↓.**
- **ICL = GD?** → anisotropic-covariance spectral analyses already exist (arXiv:2409.15582 trains
  transformers vs structured ridge under anisotropy; arXiv:2503.12734 uses anisotropy to separate
  preconditioned GD) — stronger prior art than the single Akyürek cite. The eigendirection fingerprint
  needs a direct comparison to these before any novelty claim. **Revised ↓ to LOW.**

Where the external audit is *more* generous (it calls grokking/ICL/reasoning "high / moderate–high
potential"), that is **methodological potential after harder follow-ups** (direct misalignment
geometry, a transformer, multi-model, larger samples) — not current novelty, which is what the gate
scores. Net: no verdict moved up; two moved down. Two of its "new" hits were already in this ledger.

## Bottom line (honest)
- **Empirically tested with a real net / real data / reference impl:** #2,3,4,5,6,7,11,13 (8 of 17).
- **Genuinely novel enough to post as a discovery:** **0 of 17.** The closest-to-original is the
  grokking *interaction* (#1); the one true open *gap* is NFAT5 (#17), which is biomedical and
  needs a wet lab.
- **What the program reliably produces:** (a) fast, honestly-bounded **reproductions** that often
  reveal the published claim is regime-dependent (#4, #5, #6 are genuinely informative nulls/limits);
  (b) **well-posed hypotheses** for experts (#17); (c) a working **novelty gate + harvester** that
  stops false "discoveries" before they're posted.
- This audit is itself the deliverable the method was missing: an honest ledger of what is real,
  what is tested, and what is new.

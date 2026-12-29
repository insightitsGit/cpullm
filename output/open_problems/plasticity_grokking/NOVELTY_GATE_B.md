# Gate B (before-posting novelty check) — §5.3 plasticity×grokking discriminator

**Claim checked:** "Effective learning rate, not effective-rank collapse, is the dominant lever that
gates grokking under plasticity loss (ELR re-warming fully rescues; rank-restoration only partial)."

**Date:** 2026-12-29. **Layer:** authoritative web search (+ reading the key papers).

## Verdict: CONVERGENT (confirmatory) — DO NOT POST AS NOVEL

### Why it does not clear as a discovery
1. **Lyle et al. 2025** (*What Can Grokking Teach Us About Learning Under Nonstationarity?*,
   arXiv:2507.20057) already argue the **effective learning rate is the single unifying lever** for
   grokking + primacy bias + plasticity loss ("ELR decayed too far"). Our headline conclusion *is*
   their published thesis.
2. They already run a **re-warming-vs-resets head-to-head in RL** — re-warming recovers faster than
   resets — i.e. the same comparison as ours, one domain over.
3. They explicitly leave the **grokking-specific** head-to-head (and whether rank *mediates*) as an
   **untested prediction**. Our experiment runs that prediction; it comes out as predicted.

### The one thin, non-duplicated sliver
- The grokking-specific ELR-vs-rank-reset head-to-head, **plus** the v1/v2/v3 **necessity/sufficiency
  dissection** of effective-rank collapse (rank collapse neither necessary (i) nor sufficient (ii),
  and even severe collapse rescued better by ELR (iii)). A search synthesizer did flag "a controlled
  experiment manipulating ELR and checking rank mediation" as a literature gap. This is corroboration
  in a new setting, not a new claim.

### Nearby prior art (so we cite, not collide)
- arXiv:2507.20057 — Lyle et al. (ELR account; RL rewarm-vs-reset).
- arXiv:2509.22335 — Spectral collapse drives loss of plasticity (rank account).
- arXiv:2610.35112 — Subspace Crystallization in Grokking: rank compression tracks the transition;
  "Stage 4 set by the effective learning rate" (correlational, close).
- arXiv:2407.01800 (NeurIPS 2024) — Normalization & effective learning rates in RL; ELR decay drives
  plasticity loss; layernorm revives dormant units.
- Nature 2024 (Dohare et al.) — loss of plasticity accompanied by effective-rank decrease.
- arXiv:2507.04683 — Soft Weight Rescaling recovers plasticity (rescaling ≈ raising ELR).

## Action taken
- §5.3 of the grokking article **reworded** from "nobody had run… / adjudicates a live tension" to
  honest framing: *a test (and corroboration) of Lyle et al.'s untested grokking-specific prediction*,
  with the necessity/sufficiency dissection as the only non-duplicated piece.
- **Not** to be posted (LinkedIn / public artifact) as a novel discovery. Retained as an internal,
  honestly-labelled corroboration + engine-validation result on the working branch.

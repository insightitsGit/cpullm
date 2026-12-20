# Pilot finding — SAM × width (optimizer × architecture)

**Status: UNVERIFIED_HYPOTHESIS, scope-limited simulation result.** Not a general claim
about SAM in deployed systems. Small-MNIST, MLP, fixed budget, 5 seeds, paired design.

## What the combined method did, end to end
1. **CPU-LLM grounding (stages A–C).** Corpus of 100 arXiv `cs.LG` abstracts on
   sharpness-aware minimization passed the coverage gate (grade B, share 1.0, 97
   relations). The Frontier node returned only the field **consensus** — SAM *increases*
   generalization (cited: 2010.01412, 2110.08529, 2410.14802), SAM *increases* adversarial
   robustness (2305.05392), Explicit Eigenvalue Regularization *improves* SAM (2501.12666)
   — and flagged `status=shortage` (no novel sharp lead survived its filters). Honest null
   at the abstract level: this anchor is mined out.
2. **LLM reasoning (stage D).** The grounded relations are all *unconditional* ("SAM helps
   X"). The sharpening move was to name the hidden **moderator** and make it falsifiable:
   > H1: SAM's test-accuracy gain over a matched base optimizer is **not width-invariant**.
   > H0: the gain is flat across width.
   This mirrors the validated grokking/Muon result (an optimizer's effect is conditional on
   a second factor) and is the named optimizer × architecture pilot.
3. **Simulation resolution (stage G).** `optimizer{SGD+mom, SAM(ρ=0.05)} × width{16…512} ×
   5 seeds`, paired (identical init + minibatch stream per seed), fixed budget, on a small
   MNIST subset chosen so there is a real generalization gap for a flat-minima method to
   close. 30 run-pairs, 312 s, 4 CPU cores.

## Result
- **Main effect confirmed** (reproduces the corpus consensus): SAM gain is **positive at
  every width** — all six per-width bootstrap CIs exclude 0; overall mean gain
  **+0.58 pp** (95% CI [+0.50, +0.65]).
- **Interaction is a threshold, not a monotone trend.** Gain at H=16 is **+0.19 pp**, then
  jumps to **~+0.65 pp** for H≥32 and plateaus. Narrow-vs-wide contrast **+0.46 pp**
  (95% CI [+0.36, +0.56]) — robustly non-zero, so **H1 holds**. The monotone rank test is
  weak (Spearman gain↔log₂width +0.29, CI [−0.12, +0.64]) *because* the shape is
  suppressed-then-flat, not increasing — reported honestly rather than cherry-picked.

**Sharpened claim that survives:** *SAM's generalization benefit requires a minimum width;
under capacity pressure (very narrow layer) it nearly vanishes.* This refines the textbook
unconditional "SAM improves generalization," and it rhymes with our superposition
capacity-pressure line (a narrow layer is under capacity pressure).

## Honest limitations
- One task family (small MNIST), one architecture (2-layer MLP), one ρ, one budget. The
  threshold location (≈H=32 here) is task/size-dependent and must not be read as universal.
- MLP width is a coarse "architecture" knob; depth, normalization, and real datasets are
  untested. Next steps if pursued: vary ρ, add depth/normalization, and a second task.
- The finding is a *refinement of a known effect*, not a brand-new phenomenon — which the
  method explicitly counts as a legitimate (convergent) outcome, honestly labelled.

## Files
- `SAM_WIDTH.json` — raw 30 run-pairs.
- `SAM_WIDTH_ANALYSIS.json` — per-width means, bootstrap CIs, contrasts.
- `fig_sam_width.png` — gain-vs-width (with CIs) + base-vs-SAM accuracy.
- `PILOT.md` — stages A–F log. Code: `tools/research/open_problems/sam_width/`.

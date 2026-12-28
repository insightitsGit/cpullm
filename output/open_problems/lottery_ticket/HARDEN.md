# HARDEN — Discovery #13 (Lottery tickets): stress tests

**Status: UNVERIFIED_HYPOTHESIS.** Honest, partly-refined outcome.

Core claims: (a) the winning ticket is dominated by **mask structure**; (b) the init helps **only via its sign**;
(c) exact init **magnitudes contribute ~0**.

## H1 — iterative magnitude pruning (IMP), the gold-standard LTH procedure (CONFIRMS a, b, c for the MLP)
Replacing the discovery's one-shot pruning with 5 rounds of 20%-prune-then-rewind-to-init (cumulative sparsity
0.67) on LeNet-300-100: winning 0.943 ≈ same-sign 0.944 > reinit 0.933 ≈ random-mask 0.933. Decomposition:
**mask +0.011, sign +0.011, magnitude −0.000**. The mask and sign each carry a positive share; exact magnitudes
contribute nothing — the same pattern as one-shot. (At this moderate sparsity a random mask still trains well, so
the absolute gains are small; the dominance ordering is what matters.)

## H2 — sign-shuffle control (CONFIRMS b for the MLP)
Keep the *original* init magnitudes but flip a fraction f of signs (90% sparse mask). Test accuracy falls
monotonically: f=0 → 0.942, f=0.1 → 0.939, f=0.25 → 0.936, f=0.5 → 0.920. Destroying the sign *pattern* while
preserving magnitudes degrades the ticket toward the reinit level — the init's benefit is carried by its signs,
not its magnitudes, directly and causally.

## H3 — convolutional network (REFINES: mask robust, sign-claim is MLP-specific)
Repeating the decomposition on a small CNN (conv + 2 FC) at 90% sparsity: **mask +0.079** (dominant, as in the
MLP), but the init residual flips character — **sign −0.014, magnitude +0.042**. On the CNN the init's
contribution is carried more by its *magnitudes* than its signs.

## Verdict
- **Robust:** the **mask/structure dominance** survives both iterative magnitude pruning and a change of
  architecture (CNN) — it is the largest term in every setting.
- **Confirmed for the MLP:** the init helps via its **sign** (IMP: sign = mask, magnitude ≈ 0; sign-shuffle
  degrades monotonically), and exact magnitudes contribute ~0.
- **Refined:** the "init = sign, not magnitude" claim is **MLP-specific**; on a CNN the init's (smaller) residual
  is magnitude-led. The headline "a winning ticket is mostly the mask" holds across the board; "the init matters
  only through its sign" should be stated as an MLP result, not a universal law.

Files: `lt_harden.py`, `lt_harden_plot.py`, `LT_HARDEN.json`, `fig_lt_harden.png`.

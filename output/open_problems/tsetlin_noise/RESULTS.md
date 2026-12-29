# Tsetlin Machine label-noise robustness — results (UNVERIFIED_HYPOTHESIS)

**Harvested open problem** (arXiv:2608.18659, author-stated future work): a systematic sensitivity
analysis of the standard Tsetlin Machine over clause count, specificity `s`, and vote margin `T`.
We run it for **label-noise robustness**. Reference impl: pyTsetlinMachine. Data: binarized sklearn
digits (10-class, 64 binary features), clean test set, label noise injected into TRAIN only; 3 seeds,
30 epochs. Metric: clean-test accuracy; "drop" = accuracy(η=0) − accuracy(η=0.4).

## Headline: T (vote margin) is the dominant label-noise-robustness lever
At clauses=400, s=5, higher T is dramatically more robust while clean accuracy stays flat:

| T | acc η=0 | acc η=0.4 | drop |
|---|---|---|---|
| 5 | 0.915 | 0.660 | **0.255** |
| 15 | 0.941 | 0.850 | 0.091 |
| 40 | 0.948 | 0.876 | 0.072 |
| 100 | 0.931 | 0.906 | **0.025** |

Raising T from 5→100 cuts label-noise sensitivity ~10× at essentially no clean-accuracy cost. A clean
**T × noise interaction** (T is nearly irrelevant when labels are clean).

## Two hypotheses REVERSED (the value of running it)
- **H1 was wrong — more clauses = LESS robust.** Drop over η 0→0.4 at s=5: clauses 50→0.015,
  150→0.086, 400→0.080, 1000→0.208. Extra clause capacity memorizes noisy labels (an overfitting-to-
  noise effect), trading against higher clean accuracy. Not the "voting averages out noise" intuition.
- **H2 was wrong — higher specificity s = MORE robust** (lower drop), not less. But low-clause+high-s
  has poor clean accuracy (clauses=50, s=20: clean 0.595), so s and clauses jointly set a capacity.

### clauses × s noise-sensitivity (drop η0→0.4; lower = more robust)
```
clauses\s     2       5      10      20
     50      0.089   0.015  -0.072  -0.065
    150      0.173   0.086   0.075   0.035
    400      0.211   0.080   0.117   0.095
   1000      0.319   0.208   0.098   0.125
```
Robust-AND-accurate region: moderate clauses (150–400) with moderate–high s (5–20).

## H3: error ~ 1/s — partial
At clauses=1000, η=0.4: err(s=2)=0.423, err(5)=0.270, err(10)=0.170, err(20)=0.183 vs 1/s=0.50,0.20,
0.10,0.05. Directionally decreasing with s (consistent with ~1/s for small/moderate s) but **saturates
/ reverses at s=20** — not a clean 1/s law.

## Honest scope / limitations
- One dataset (binarized digits), one reference implementation, 3 seeds, fixed binarization threshold,
  30 epochs, T not re-tuned per clause count. Not a claim about other datasets/architectures.
- "drop" is a coarse sensitivity summary; full η-curves are in TSET.json.
- UNVERIFIED_HYPOTHESIS. Must pass Gate B (is this specific characterization already published?) before
  any write-up or posting.

# Lottery tickets: the mask, not the numbers (structure + the right signs)

**Discovery #13** — Amin Parva, Independent Researcher. Status: **UNVERIFIED_HYPOTHESIS** (LeNet-300-100 on
MNIST, one-shot magnitude pruning; not a claim about any deployed network).

## The debate
- **Frankle & Carbin (2019):** a winning ticket needs its *original init values* ("winning lottery numbers").
- **Ramanujan et al. (2020):** masks on random nets can match dense — the *structure* carries it.
- **Zhou et al. (2019):** what matters about the init is largely its *sign*.

## The reconciliation
A single ablation partitions the winning-ticket advantage into **mask structure / init sign / init magnitude**,
tracked vs sparsity:
- **Mask structure dominates and grows with sparsity** (random mask collapses to 0.65 at 97% sparsity; winning
  holds 0.92 → +0.274).
- **The init helps only through its SIGN** (same-sign reinit recovers nearly all of the init's benefit).
- **Exact init magnitudes contribute ~0** (≤0.006 everywhere).

A winning ticket = a trainable sparse connectivity seeded with the right signs, not lucky values.

## Files
- `lottery-ticket-mask-or-the-numbers.pdf` / `.html` — article (3pp).
- `fig_lt.png` — 3-panel figure (accuracy vs sparsity · decomposition · 97% split).
- Code: `tools/research/open_problems/lottery_ticket/` (lt_sim.py, lt_plot.py).
- Data: `output/open_problems/lottery_ticket/` — LT.json; SCAN.md + FINDING.md alongside.

## Reproduce
```
python tools/research/open_problems/lottery_ticket/lt_sim.py
python tools/research/open_problems/lottery_ticket/lt_plot.py
```

## Honest scope
One MLP, MNIST, one-shot pruning, sparsities to 97%, 2 seeds. Controlled ablation, not causal proof. Frankle &
Carbin / Zhou / Ramanujan are prior art; the contribution is the explicit mask/sign/magnitude partition vs
sparsity.

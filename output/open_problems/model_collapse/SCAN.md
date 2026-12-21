# Discovery #5 — scan record (hot topic: AI model collapse)

Strategy shift (user): aim the method at a high-attention topic with a genuine, resolvable split.

## Anchor
| anchor | source | result |
|---|---|---|
| model collapse | arXiv cs.LG (150) | **GATE PASS** grade B, topic share 1.0, 160 relations, **33 leads** ✓ |

Engine surfaced the self-consuming-training tension (self-consuming paradigm → collapse; mutual
reinforcement + prolonged training jointly drive collapse; mitigations such as verify–revise, TCE,
RA-Reflow).

## Web novelty check (decisive)
The primary literature is genuinely split, not settled:
- Shumailov et al. 2024 (*Nature*): replacing real with synthetic → collapse.
- Gerstgrasser et al. 2024 / ICML 2025 ("Is Model Collapse Inevitable?"): accumulating real +
  synthetic avoids collapse.
- Dohmatob et al. (ICLR 2025): small synthetic fractions degrade a regression model.
- Barzilai & Shamir / position paper (arXiv 2503.03150): accumulation may only *delay*; collapse
  needs real data to vanish in proportion, not merely to be mixed with synthetic.

The contradiction is only apparent — it resolves around the **trajectory of real data**. Sharpened to:
is collapse a critical-fraction phenomenon or a knife-edge at exactly zero real data, with a
quantifiable bounded degradation otherwise? → prototyped (see FINDING.md).

Grounding dir: `output/open_problems/frontier_model_collapse_mc/`.

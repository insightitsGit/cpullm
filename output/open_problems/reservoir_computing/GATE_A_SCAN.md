# Quiet-AI field scan + Gate A — reservoir computing (2026-12-29)

Goal: leave the saturated training-dynamics cluster (grokking/optimizers/plasticity/BatchNorm — all
picked clean) for a genuinely quieter, CPU-simulatable AI sub-field where novelty is findable.

## Fields scanned
| Field | CPU-sim | Open problems are… | Verdict |
|---|---|---|---|
| Reservoir computing / ESN | trivial | empirical & contested (edge-of-chaos, memory–nonlinearity, optimal ρ) | chosen |
| Tsetlin machines | yes | mostly convergence **proofs** (AND/multi-clause) — not experiment-shaped | skip |
| Hyperdimensional / VSA | partly | capacity theory largely analyzed (Clarkson 2023); binding near hot LLM area | skip |

## Candidate lead (reservoir computing)
"ρ (spectral radius) and γ (input scaling) are interchangeable controllers of the memory↔nonlinearity
balance; along an iso-performance ridge they trade off against a conserved budget, so there is no
universal edge-of-chaos optimum."

## Gate A verdict: FAIL (KNOWN-WEAK)
The pieces are all published:
- **Conserved total capacity = Dambre et al. 2012** (*Information Processing Capacity of Dynamical
  Systems*, Sci. Rep. 2): "all dynamical systems with fading memory and linearly independent internal
  variables have in principle the same total normalized capacity." The "conserved budget" IS this.
- **Task-dependent ρ (can exceed 1; higher for more memory)** — ESN practical guide (Lukoševičius);
  hyper-sphere ESN paper. Folklore.
- **Input scaling low→memory / high→nonlinearity** — already published.
- **Nonlinearity can live in the readout instead of the reservoir** — Next-Generation Reservoir
  Computing (Gauthier et al. 2021, Nat. Commun.).
Only unstated sliver: the precise *geometric* ρ↔γ iso-performance-ridge equivalence — one trivial step
from Dambre's conserved capacity, so folklore-risk, not clean novelty.

## Meta-finding (now consistent across hot AND quiet AI)
The novelty gate has returned KNOWN/CONVERGENT on: ~9 hot-AI topics, 3 AI interaction-pairs, the
plasticity×grokking discriminator (Lyle), a biomedical cross-join (NFAT5, half-eaten by a 2026 paper),
and now a quiet AI field (reservoir computing). The bottleneck is structural, not topic-selection:
the simulatable-and-therefore-cheap questions are exactly the ones a field's experts have already run.

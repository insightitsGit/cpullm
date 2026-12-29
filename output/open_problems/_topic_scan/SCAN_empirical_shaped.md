# Empirical-shaped topic scan — quiet, CPU-simulatable open-answer gaps

Goal: find an open problem whose *open part* is an **empirical phenomenon to measure**
(not a theorem to prove), answerable by a small CPU simulation **to closure**, in a
**quiet** sub-area. Driven by `open_problem_harvester.py --mode scan/futurework`.

## Sub-areas scanned (harvester `scan`, abstracts)
reservoir computing · Tsetlin machine · associative memory · neural cellular automata ·
extreme learning / random features · hyperdimensional computing · sparse coding / dictionary
learning · coupled oscillators · spiking NN · lazy training / NTK.

Abstract-scan yield is sparse (abstracts rarely spell out an open problem); the live hits:

## Shortlist + Gate-A verdicts

### [BORDERLINE] SAE "diffuse phase" mechanism — arXiv:2609.10299 (2026-09)
"A Dominant Diffuse Phase in the Sparse Autoencoder Phase Diagram." Ran the MAIS-O43
controlled experiment (recover synthetic dictionary vs feature-merging across nesting
fraction gamma, sparsity lambda, dictionary size M). Found a surprise third regime: a
reproducible **diffuse phase** — near-perfect reconstruction, but learned atoms far from
true features (median best cosine 0.5-0.7 vs 0.95 criterion), codes ~10x denser than
ground truth. Zero recoveries, zero merges across 165-cell grid (3,500 fits).
- Explicitly open: *"Whether that difference is due to amortization (MAIS-O39), the
  many-feature distribution, finite-sample effects, or the optimization path itself
  remains open."*
- **Form:** PASS — controlled experiment, formally-posed open problem, CPU-simulatable to closure.
- **Still-open:** PARTIAL — the *amortization* axis is already answered (provable
  amortization gap: arXiv:2411.13117; ICLR 2026 "The Price of Amortized Inference" —
  non/semi-amortized beats fully-amortized across SAE variants). Genuine residue = the
  **optimization-path** axis: does the trained SAE sit in the diffuse phase while the exact
  objective's near-global minimizer *merges*? Decidable on small problems; amortization
  papers do not settle it.
- **Quiet:** FAIL — hottest corner of interpretability; organized MAIS open-problems project
  + multiple 2025-26 papers circling. The "hot neighborhood -> reproduction" trap.
- **Realistic ceiling:** T1/T2 (clean optimization-path diagnostic), not a discovery.

### [CHECK] Linear associative memory above critical load — arXiv:2612.00075 (2026-11)
"Above the Critical Load: Maximizing Factual Recall in a Saturated Linear Associative
Memory." Open residue: *"left open what remains retrievable beyond [capacity] limits."*
- **Form:** PASS — outer-product memory matrix, measure retrieval above critical load; CPU-simulatable.
- **Quiet:** better — associative-memory capacity is classical/quiet.
- **Caveat:** the paper itself targets recall above critical load; need to check how much of
  the residue it already closes before committing.

### Declined on form
- Muon Newton-Schulz guarantees (arXiv:2610.03306): theorem-shaped (convergence guarantee);
  also too adjacent to A1.
- Spiking-NN "extend local feedback to deeper nets" (2612.13175, 2611.09295): engineering
  (extend a method), not open-answer science.
- Coupled-oscillator "reproduce synchronization from data at large scale" (2610.30632):
  method-building + "large-scale" cuts against CPU.
- Reservoir "why reservoirs learn / how to choose architectures" (2610.04343): too broad/philosophical.
- HDC "embedding unstructured data remains open" (2609.28409): too vague.

## Round B — associative memory vetted: DECLINED
arXiv:2612.00075's own abstract shows it *resolves* the residue analytically: proves max
recall fraction -> 1/s above the perfect-recall threshold, equal-strength rank-truncation ->
vanishing recall, preselected fraction r<1/s -> recall r, priority/frequency-ordered writing
optimal. A theorem paper that closes "what remains retrievable past capacity." Nothing
simulatable-and-open left.

## Round C — keep scanning (futurework + listing in quieter cats): no quiet+sharp hit
- Reservoir computing (2610.04343): quiet + CPU-simulatable, but open problems are
  theory-building ("why reservoirs learn", "constructive theory of RC") — not a sharp
  phenomenon to measure. Decline (form).
- Self-assembling brain / emergent routing (2611.31629): developmental-neuro framing, vague. Decline.
- LLM post-training merging arithmetic (2612.17722): not CPU-simulatable at scale + hot. Decline.
- Connectome reservoirs (2606.09902): niche + needs connectome data + "optimize further"
  (engineering, not characterization). Decline.
- stat.ML "Open Problem:" listings are COLT-style theory (regret/bandit bounds) — theorem-shaped.

**Pattern found:** sharp, simulatable, author-posed *empirical* open problems cluster in HOT
areas (SAE interpretability); QUIET areas pose BROAD / theory-shaped open problems. This is the
same tension the branch audits flagged.

## Standing decision
Best-posed empirical gap remains the SAE optimization-path residue (hot neighborhood, honest
ceiling T2 diagnostic). Quiet alternative requires *constructing* a sharp question ourselves in
reservoir computing (valid but less grounded in an author-posed problem). Recommendation: take
the SAE optimization-path residue as an explicitly-labeled T2 diagnostic (it isolates an axis
the amortization literature does NOT settle), rather than keep scanning or re-enter a hot area
claiming more than T2.

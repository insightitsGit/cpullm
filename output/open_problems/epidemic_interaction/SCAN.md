# Multi-anchor domain scan (2026-12-20)

Goal: move beyond AI training dynamics (grokking/superposition/SAM) and find a
simulation-provable open problem in a domain the engine actually grounds well.
Ran the discovery pipeline on three tight anchors across quantum / networks / physics.

| Anchor | arXiv query | Gate | Frontier status | Leads |
|---|---|---|---|---|
| barren plateau (quantum) | `abs:"barren plateau" AND cat:quant-ph` | PASS C, share 1.0, 77 rel | **shortage** | **1** |
| explosive synchronization (physics) | `abs:"explosive synchronization"` | PASS C, share 1.0, 32 rel | hypotheses | 12 |
| **epidemic threshold (networks)** | `abs:"epidemic threshold" AND (physics.soc-ph OR q-bio.PE OR cs.SI)` | PASS C, share 1.0, 64 rel | **hypotheses** | **40** |

**Decision: epidemic threshold.** By far the richest relation structure (40 leads, 43
scoped edges, status=hypotheses — not shortage), confirming the survey-50 finding that the
engine mines network/disease-spreading literature best. Quantum barren-plateau came back as
thin consensus (1 lead) like SAM; synchronization was moderate but on only 65 abstracts.

Within the 40 epidemic leads, most are noisy co-variation, but a cluster of **interaction-
sign** leads stood out AND the corpus contradicted itself on the sign:
- compound / super-additive: #6, #29, #38
- saturate / offset / overlap: #13, #16, #34, #37

That split is the open problem taken to simulation (see FINDING.md).
Raw: `output/open_problems/frontier_epidemic_threshold_scan_net/frontier_raw.json`.

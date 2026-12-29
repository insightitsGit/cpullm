# Gate B — Tsetlin label-noise sensitivity characterization (2026-12-29)

**Claim checked:** vote-margin T is the dominant label-noise-robustness lever in the standard TM;
more clauses → less label-noise-robust; higher s → more robust (needs enough clauses); error ~1/s
(partial).

## Verdict: CONVERGENT (directions known/designed-in) + NOVEL quantification — DO NOT POST AS DISCOVERY

### Genuinely new (unpublished)
- Two independent deep searches find **no study** that sweeps T under label noise, or sweeps s × clause
  count under label noise, and measures the effect. Our quantified interaction maps (T×noise curve,
  clauses×s label-noise heatmap) are unpublished — we ran the systematic sensitivity analysis that
  arXiv:2608.18659 explicitly deferred.

### But the headline directions are already known / designed-in
- **"More clauses capture noise"** is explicitly stated in **Drop Clause (arXiv:2105.14506)**: "clauses
  are prone to capture noise… on decreasing the number of clauses, there was a proportionate decrease
  in performance." Our H1-reversal (more clauses = less robust) converges with this.
- **"T adds noise robustness"** is the **original TM design rationale** (1804.01508): the threshold
  "was introduced to render the architecture more robust towards noise." Our T×noise curve quantifies
  a designed-in property.
- Relational TM (2102.10952) already showed graceful degradation under 1–10% label noise; a text-
  classification thesis reports TM has "reasonably low impact" from label noise.

### Net
A confirmatory **quantification** of known/expected directions (same family as the grokking §5.3
corroboration), plus minor honest nuances: s non-monotonicity, and error~1/s holding only for
small/moderate s then saturating. Legitimate as a careful empirical characterization / practitioner
guidance, NOT as a novel discovery. Not for public posting as "new."

## Lesson for the harvester (important)
The harvester fixed SOURCING — it handed us a genuinely *unrun* experiment, which hot-topic search
never did. But **"remains future work" ≠ "answer unknown."** Such statements split into:
  (a) genuinely open (answer unknown), vs
  (b) unsystematized (answer expected/designed-in, nobody bothered to map it).
Tsetlin was mostly (b). Refinement: the harvester/gate should prefer future-work statements whose
ANSWER is not already implied by existing results or design rationale, and Gate B must always ask
"is the answer known even if the experiment was never run?" (it did here, and caught it).

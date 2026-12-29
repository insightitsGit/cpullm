# Gate A — "Is AdamW effective under heavy-tailed noise?" (arXiv:2606.23676) — 2026-12-29

**Source:** harvester `listing` mode surfaced this posed open problem (Yu, Tao, Wan, Luo, Zhang).
Open question: can AdamW converge under heavy-tailed gradient noise, or does its second-moment
accumulator (denominator memory) create a genuine obstruction? Sign-based methods (Lion, Muon) and
AdaGrad already have heavy-tailed rates; AdamW has no rigorous theory.

## Verdict: PASS-as-source, FAIL-for-us (do not prototype). Two disqualifiers:
1. **Proof-shaped, not simulatable.** The genuinely-open part is a rigorous AdamW convergence theorem.
   A CPU simulation cannot close it — we would only produce an empirical sketch, not the missing proof.
2. **Simulatable neighborhood is HOT (negative novelty signal) and already covered.** 2026 theory +
   empirics on Adam under heavy tails are active and close to any sim we'd run:
   - 2603.03099 "Why Adam Can Beat SGD: Second-Moment Normalization Yields Sharper Tails" (the Adam-vs-SGD-under-heavy-tails empirics)
   - 2608.15824 "Second-Moment Memory in Coordinatewise Adam" (the denominator-memory mechanism directly)
   - 2607.27383 (UAI 2026), 2611.03201, 2612.33258 (sharp rates, phase transition p=6/5), 2611.09596.

## Why this is the gate working, not a dead end
The harvester fixed SOURCING (a real, author-posed open problem — better than hot-topic fishing). Gate A
then correctly applied two v2 filters: (a) *is the open part simulatable to closure?* (no — it's a
theorem) and (b) *is the simulatable neighborhood already crowded?* (yes). This is the "unrun ≠ unknown"
discipline plus the "simulatable vs novel" tension, caught before any build. Logged as a benchmark-worthy
negative: a real open problem correctly declined for method-fit, not for lack of openness.

## Carry-forward for the next scan
The `listing` harvest returned mostly surveys + proof-shaped theory open problems. To find an
EMPIRICAL-shaped, quiet, CPU-simulatable open-answer gap, next time run `scan`/`futurework` over
specific quiet simulatable sub-areas (e.g., a concrete measurable mechanism an applied paper defers),
and require the open part to be an *empirical characterization*, not a theorem.

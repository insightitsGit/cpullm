# Implementation plan

1. Inspect diagnostic run and exact rule joins; archive observed counters.
2. Implement experimental indexed closure outside production route. Preserve canonical round ordering and existing proof verifier.
3. Differential test all rule families against exhaustive closure on uncapped inputs, including proof IDs, verdicts, conflicts and input permutations.
4. Benchmark 5, 10, 15, 20, 25 and longer chains within existing limits. Record cap reasons and actual rule evaluations. Do not raise limits to hide inefficiency.
5. Implement incremental pair deduplication only after indexed parity is established.
6. Implement goal-directed transitive search with explicit completeness and conflict checks; fallback for unsupported mixed rules.
7. Add adversarial retrieval controls and real datasets; integrate only after review.

Acceptance: no semantic regressions on uncapped cases, verified proofs, deterministic outputs, fail-closed caps, 20-edge chain completed under existing budget. Longer chains are exploratory. Each stage records commit, commands, observed results and blockers. Main remains untouched.

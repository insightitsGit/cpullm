# Implementation plan

1. Inspect diagnostic run and exact rule joins; archive observed counters.
2. Implement experimental indexed closure outside production route. Preserve canonical round ordering and existing proof verifier.
3. Differential test all rule families against exhaustive closure on uncapped inputs, including proof IDs, verdicts, conflicts and input permutations.
4. Benchmark 5, 10, 15, 20, 25 and longer chains within existing limits. Record cap reasons and actual rule evaluations. Do not raise limits to hide inefficiency.
5. Implement incremental pair deduplication only after indexed parity is established.
6. Implement goal-directed transitive search with explicit completeness and conflict checks; fallback for unsupported mixed rules.
7. Add adversarial retrieval controls and real datasets; integrate only after review.

Acceptance: no semantic regressions on uncapped cases, verified proofs, deterministic outputs, fail-closed caps, 20-edge chain completed under existing budget. Longer chains are exploratory. Each stage records commit, commands, observed results and blockers. Main remains untouched.


## Execution ledger
Diagnostic run 48723721395: 20-edge chain found verified 39-step proof but exhausted 100000 pair evaluations, only 3621 productive. Indexed run 48724087826 passed parity and solved 20/25 edges. Incremental run 48724868648 passed parity, 20 edges 16.95ms versus indexed 62.88ms. Both hit 1024 states at 50/100 edges. Goal ordering prototype 77dce6b, tests 2020523, workflow 48726048103 pending. Goal strategy is experimental and may choose different proofs; equivalence beyond selected-proof conflict policy unproven. Next add strategy-specific replay and opt-in persistent integration.

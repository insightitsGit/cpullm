# Benchmark annotation audit: v1 initial run

The first 600-case execution completed the existing SUN regression suite (75 passed, 659 subtests passed), then stopped the competition runner because it detected 76 SUN proof outcomes whose gold labels had been set to abstention.

All 76 were in two case patterns:
- `if_unknown`: a source rule has an explicit antecedent, but the scenario does not establish that antecedent.
- `and_missing`: one conjunct is established and another conjunct is missing.

SUN returned `conditional`, not an unconditional yes/no. Review of the task semantics showed that this is a valid sufficient-condition result: the rule establishes the outcome if the missing condition is later satisfied, without claiming that the condition currently holds. The original gold labels incorrectly treated a valid conditional conclusion as a required abstention.

The benchmark labels were corrected to expect `conditional` for these two patterns. No SUN or Main source code was changed. The runner continues to fail closed on any proof whose decision does not match the reviewed gold label, and the corrected benchmark must be rerun before reporting comparative scores.

This is an annotation correction, not a SUN implementation fix. The first-run metrics (Main 100.0%, SUN 87.3%) are superseded and must not be used as final comparative results.

# SUN vs Main competition v1

This benchmark runs existing Main and SUN paths independently on identical inputs. Frontier is excluded.

## Arms

- **B0:** transparent direct-match reference.
- **M:** Main's existing semantic foundation, qualified relation extraction, and condition-binding path.
- **S:** SUN's existing source logical compiler and scoped replay verifier.

Gold labels are used only by the evaluator after both systems return. The runner repeats each call to check determinism and validates evidence spans and hashes against exact source text.

## Cohorts

1. **600 controlled cases:** 20 relation families × 2 synthetic domains × 15 patterns. Measures bounded ground-rule logic.
2. **14 natural-language diagnostic cases:** conditional permission, missing antecedents, negation, modality, contradictions, exceptions, quantifiers, identity near-misses, passive roles, temporal modifiers, and permission questions. This is diagnostic, not a held-out or representative generalization set.

## Run

```bash
python -m pip install -e .
python benchmarks/sun-main-v1/runner.py artifacts/sun-main-v1
```

CI uploads `results.json` and `summary.md` as a workflow artifact.

## Limits

These cohorts do not establish unrestricted language understanding. M and S share lower-level proof infrastructure, so the comparison measures the incremental capability of their respective paths, not completely disjoint codebases. A held-out natural-language cohort, a formal-premise cohort, and a matched end-to-end application cohort remain necessary before making a broad architectural decision.

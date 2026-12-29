# SUN vs Main competition v1

This benchmark runs existing Main and SUN paths independently on identical inputs. Frontier is excluded.

## Arms
- **B0:** transparent direct-match reference.
- **M:** Main's existing semantic foundation, qualified relation extraction, and condition-binding path.
- **S:** SUN's existing source logical compiler and scoped replay verifier.

Gold labels are used only by the evaluator after both systems return. The runner repeats each call to check determinism and validates evidence spans and hashes against exact source text.

## Run
```bash
python -m pip install -e .
python benchmarks/sun-main-v1/runner.py artifacts/sun-main-v1
```

CI uploads `results.json` and `summary.md` as a workflow artifact.

## Limits
This 600-case cohort covers controlled synthetic ground-rule logic across 20 relation families, two domains, and 15 patterns. It is not a general-language leaderboard. M and S share lower-level proof infrastructure, so the comparison measures the incremental capability of their respective paths. A held-out natural-language cohort and a formal-premise cohort must follow.

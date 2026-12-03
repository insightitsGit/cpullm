# Collatz through the combined loop

The model proposes, the Math node computes (`cpu_llm.math_probe`), and Derive proves. Claude acted as the model;
its policy is in `tools/research/collatz/combined_run.py`, and it saw only what the loop sent back. The full
receipt is in [collatz_combined_run.json](collatz_combined_run.json). Time: about 4 s on 4 CPU cores.

**Result: the conjecture stays `open_problem`.** Twelve lemmas were derived, one false step was caught, and the
computations reproduce the known numbers. Nothing here is new mathematics.

## The idea the loop used

Write n = 2^j·k + r. While fewer than j halvings have been taken, every n in the class has the same parity at
each step. So after a odd steps and j halvings, the whole class has T(n) = (3^a·n + c)/2^j. If 3^a < 2^j, every n
in the class above a small threshold drops below itself, and a smallest counterexample cannot lie there. This is
the stopping-time argument of Terras (1976).

## Rounds

| Round | Proposed | Checked by | Result |
|---|---|---|---|
| 1 | every trajectory for n ≤ 200,000 | Math node | all reach 1; longest n = 156,159, 382 steps (evidence) |
| 1 | classes mod 2^16 that descend | Math node | 63,422 of 65,536; 2,114 remain (3.23%) |
| 1 | classes mod 2^20 that descend | Math node | 1,021,248 of 1,048,576; 27,328 remain (2.61%) |
| 2 | n = 4k + 1: 3n + 1 is divisible by 4, and (3n + 1)/4 = 3k + 1 | Derive | **derived** (2 lemmas) |
| 2 | n = 16k + 3: four steps ending in T(n) = 9k + 2 | Derive | **derived** (4 lemmas) |
| 2 | "(3(16k + 7) + 1)/2 is even", a wrong parity step sent on purpose | Math node | **false** at k = 1 (35) |
| 2 | "Every positive integer reaches 1" | Derive | not in the grammar |
| 3 | n = 32k + 11: six steps ending in T(n) = 27k + 10 | Derive | **derived** (6 lemmas) |
| 3 | every trajectory for n ≤ 24, the largest threshold | Math node | all reach 1 |

The counts of remaining classes (2,114 mod 2^16 and 27,328 mod 2^20) match OEIS A076227.

## What follows

- **Derive-checked.** Each derived chain shows that every n in 4k + 1, 16k + 3 or 32k + 11 with k ≥ 1 reaches a
  value below itself: 3k + 1, 9k + 2 or 27k + 10. Even numbers halve. Together these classes hold 27/32 of all
  integers. The final inequality (for example 9k + 2 < 16k + 3) is one line, but Derive has no inequality form and
  did not check it.
- **Computed, not Derive-checked per class.** 97.4% of the classes mod 2^20 descend, every n above 24 in them
  drops below itself, and n ≤ 24 was checked directly.
- **What stays open.** The remaining classes never run out: n = 2^j − 1 rises for j steps, so the class
  2^j − 1 mod 2^j never descends within j halvings. The remaining fraction tends to 0 (Terras), which proves
  "almost all n have a finite stopping time", not that every n reaches 1. Closing the gap needs an argument
  about the remaining classes, such as cycles or growth, which this method does not give. The model named the
  knowledge-base gaps: stopping time, parity vector and strong induction.

## A bug the run found

The first run labelled three true statements such as "(3(16k + 3) + 1)/2 is odd" as false. The Math node's
integer screen read "is odd" as "is divisible by 2". The screen now tests odd as odd, with a test. This bug was in
the screen from the start, so any earlier "is odd" proposal would have been wrongly refuted.

## Why Goldbach gives less

The loop can check Goldbach up to a bound (`probe goldbach`) and derive parity lemmas such as "the sum of two odd
numbers is even". Unlike Collatz, it has no class-by-class structure that turns a computation into a family of
Derive lemmas, so the combination adds little beyond the computation.

## Reproduce

```bash
python tools/research/collatz/combined_run.py run.json     # about 4 s
pytest tests/test_math_probe.py -k collatz
```

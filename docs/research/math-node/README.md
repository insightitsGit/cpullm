# Investigation: mathematics in CPU-LLM, and roots of big numbers

Branch `research/math-node`, 2026-11-30. The scripts and raw data are in this folder:
- `exact_roots.py` is the prototype;
- `capability_probe.py` and `capability_probe.json` hold the problem-class probe;
- `benchmark.json` holds the root and factorization timings.

## 1. What the engine does today

Math goes through `agents/math.py`, a small arithmetic evaluator:
- `+ − × ÷ % **` with 50-digit `Decimal` precision;
- percent, sum, product and average;
- square root only;
- exponents up to 64.

Strict mode has its own exact `+ − ×` at 100 digits. Nothing handles algebra, calculus, number theory beyond
`%`, or any root other than the square root.

**Correctness bugs found.** All three were reproduced through `Appliance.ask` and returned `answered`:

| Prompt | Engine reply | Correct |
|---|---|---|
| `Calculate 123456789012345678901234567890 * 987654321098765432109876543210` | `…0327 0000000000…` (rounded after 50 digits) | `121932631137021795226185032733622923332237463801111263526900` |
| `Calculate the square root of 152415787532388367504953515625361987875019051998750190521` | `12345678901234567890123456790` | `12345678901234567890123456789` (exact; the input is that number squared) |
| `Solve x^2 - 5x + 6 = 0` | `2-5 = -3.` | `x = 2` or `x = 3` |

Other missed cases:
- `Calculate 2 ** 200` is refused; exact integer powers are cheap.
- Cube roots, k-th roots, primality, factorization, gcd and factorials are not understood. These correctly fall
  through to `insufficient_evidence`.

**The first two bugs break the engine's own contract.** The reply has the form "expression = value" and is
labelled `answered`, but the value is rounded. The preprint describes arithmetic as exact. The third bug is worse:
the extractor finds a sub-expression ("2 - 5") inside an equation and answers that instead of the question.

## 2. Can CPU-LLM solve "any" mathematical problem?

No engine can, and CPU-LLM should not claim to. Open problems, new proofs and ambiguous word problems have no
mechanical procedure. A broad, well-defined set of problem classes, however, can be **solved deterministically on
CPU and then checked independently**. That fits CPU-LLM's principles: no generated wording, exact or replayable
results, explicit refusal outside scope, and budgets.

SymPy 1.14 is already installed as a PyTorch dependency, so it adds no new requirement.

| Problem class (probe) | Answer | Independent check | Time |
|---|---|---|---|
| Exact big-integer arithmetic | exact | divisibility | <1 ms |
| Polynomial equation x² − 5x + 6 = 0 | 2, 3 | substitution (exact) | 0.22 s |
| Quintic x⁵ − x − 1 = 0 | 5 exact algebraic roots (`CRootOf`) | root count; isolating intervals possible | 0.05 s |
| Linear system | x = 2, y = 1 | substitution (exact) | <0.01 s |
| Derivative of x³ sin x | x³ cos x + 3x² sin x | integrate back (exact) | 0.39 s |
| Integral of x eˣ | (x − 1)eˣ | differentiate back (exact) | 0.77 s |
| ∫ e^(−x²) over ℝ | √π | numerical quadrature (numeric) | 0.17 s |
| lim sin x / x at 0 | 1 | evaluation near 0 (numeric) | <0.01 s |
| ODE f″ + f = 0 | C₁ sin t + C₂ cos t | `checkodesol` (exact) | 0.03 s |
| Σ 1/n² | π²/6 | partial sum (numeric) | 0.07 s |
| Inequality x² < 4 | (−2, 2) | interval (exact) | 0.02 s |
| gcd, 30!, inverse mod p | 12, …, 29 | definitional check (exact) | <1 ms |
| Eigenvalues of [[2,1],[1,2]] | 3, 1 | characteristic polynomial (exact) | <0.01 s |
| Identity: sum of the first n odd numbers is n² | 0 difference | symbolic simplification | <0.01 s |
| Collatz conjecture | — | refused: open problem | — |

## 3. Proposed node: Math (exact computation with certificates)

**Principle.** A math answer is published only when an independent check confirms it. The solver may be
heuristic; the published claim is not.

1. **Trigger.** Use an explicit prefix (`Math: …`, `Solve …`, `Differentiate …`, `Integrate …`, `Factor …`,
   `Root …`) or `ask(..., math={...})`. Arithmetic the current node handles correctly keeps its route.
2. **Parse safely.** Build SymPy objects from an AST allow-list: numbers, symbols, `+ − × ÷ **`, and named functions
   such as `sin` and `log`. Never call `sympify` or `parse_expr` on user text, because both `eval` strings. Limits:
   1,000 characters, 10⁶ digits, an exponent cap and a node-count cap. An ambiguous reading gets
   `needs_clarification`, with the reading shown.
3. **Classify** into a supported class: arithmetic, root, polynomial or algebraic equation, system, inequality,
   derivative, integral, limit, series, ODE, linear algebra, number theory, or identity. Anything else is
   `unsupported`, with the reason (for example "open problem" or "proof requested").
4. **Solve** in a worker process with a wall-clock limit. SymPy can run for a long time, and only a process can be
   stopped safely. A budget stop gives `partial`.
5. **Certify** with a checker that does not reuse the solver path. The statuses follow the strength of the check:
   - **`computed`:** an exact check passed. Examples: substitution, differentiating back, multiplying factors back,
     r^k ≤ N < (r+1)^k, `checkodesol`, or a deterministic primality proof.
   - **`computed_numeric_check`:** only a numerical check, at a stated tolerance and sample points.
   - **`unverified_computation`:** the solver answered, but no check exists for the class. Not published by default.
6. **Receipt.** It holds the parsed expression, the class, the answer, the certificate with check kind, inputs and
   result, budgets and timings. When an input number came from a document, the receipt cites it.
7. **Strict mode.** Only `computed` results are allowed, as with today's exact arithmetic. They are computation,
   not generated wording.

**Fix first, in the existing arithmetic node:**
- use exact `int` or `Fraction` arithmetic, falling back to `Decimal` only for real decimals;
- refuse, or hand to the math node, any prompt containing `=` or a variable;
- compute exact integer powers up to a digit limit instead of refusing;
- compute integer square roots exactly, and decimal ones with stated precision.

## 4. Topic 2: roots of a big number

Benchmarks from `exact_roots.py` on this CPU. Every row passed its certificate check:

| Task | Size | Time |
|---|---|---|
| Exact square root of a perfect square | 50, 1,000, 10,000, 100,000 digits | <1 ms, <1 ms, 6 ms, 0.18 s |
| Integer cube root (floor) with r³ ≤ N < (r+1)³ | 100,000 digits | 0.19 s |
| √2 to 1,000 decimals (certified interval) | — | <1 ms |
| 7th root of 2¹²⁷ − 1 to 200 decimals | 39 digits | <1 ms |
| Factorization of a smooth 57-digit number | 57 digits | <1 ms |
| Factorization of a product of two 12-digit primes | 25 digits | 4 ms |
| Factorization of a product of two 20-digit primes | 40 digits | 6.7 s |
| Primality of 2¹²⁷ − 1 | 39 digits | <1 ms (BPSW; deterministic Miller–Rabin covers up to 3.3 × 10²⁴) |

**Conclusions:**
- **k-th roots are easy at any practical size.** Integer roots come with an exact certificate, and decimal roots
  with a certified interval. A 100,000-digit number takes 0.2 s on CPU. Today's engine rounds even a 57-digit square
  root wrongly.
- **Polynomial roots are feasible.** They are exact when expressible in radicals, and otherwise exact algebraic
  roots with isolating intervals.
- **Prime factors ("roots" in the factorization sense) are hard.** They are practical up to roughly 40–50 digits
  for products of two large primes. Beyond that, the time grows sub-exponentially. Cryptographic sizes such as
  RSA-2048 are infeasible for any classical computer, and no node changes that. The engine should return the
  factors it found, the unfactored remainder and a `partial` status, never a guess.
- **Primality certificates differ in strength.** Proofs are cheap below 3.3 × 10²⁴. Above that, BPSW is used and
  labelled as a strong test, not a proof. Primality proofs such as ECPP could be added for larger numbers.

## 5. Recommended next steps

1. Fix the three arithmetic bugs, with regression tests for big products, exact square roots and the equation
   case.
2. Add the Math node in steps:
   - roots, number theory and exact arithmetic, which have the strongest certificates;
   - algebra and systems;
   - calculus, ODEs and series;
   - linear algebra.

   Each step comes with a probe set of matched positive cases, malformed or ambiguous inputs, open problems and
   budget-exceeding inputs.
3. Measure on a frozen benchmark: correct and verified, wrong (this must be 0), refused-correctly, and refused
   but solvable.

## 6. Implemented (branch `research/math-node`)

- **Arithmetic node fixed.**
  - Exact rationals; exact big products and powers up to 100,000 digits.
  - Exact square roots of perfect squares.
  - "≈ … (rounded to 50 significant digits)" for non-terminating results.
  - Equations and variables are refused instead of answered with a fragment.
  - Regression tests are in `tests/test_math.py`.
- **Math node** in `src/cpu_llm/math_node.py`, following section 3:
  - safe AST parsing;
  - the classes in the README table;
  - a budgeted worker process for symbolic work;
  - independent checks;
  - the statuses `computed`, `computed_approximate`, `unverified`, `partial`, `needs_clarification` and
    `unsupported`.

  It is wired into `ask(compute=...)`, `/v1/ask`, the flag contract and `cpu-llm-ask --compute`. Tests are in
  `tests/test_math_node.py`.
- **Frozen benchmark v1** (`benchmark_v1.py`, results in `benchmark_v1_results.json`):
  - 42 of 42 solvable problems correct and verified: 34 exactly checked, 8 with a numeric or probabilistic check;
  - **0 wrong answers published**;
  - 5 of 5 correct refusals (two open problems or proofs, two malformed inputs, one code-injection attempt).

  The first run had one budget stop: the limit of (1 + 1/n)^n. The cause was the check, which evaluated a huge
  exact power, not the solver. The check now uses 60-digit floating point.
- **Cost.** Through `Appliance.ask`, a symbolic problem takes about 2.5 s, most of it starting the worker process
  and importing SymPy. Number problems are instant. A persistent worker would remove the start-up cost.

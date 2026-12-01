# Handoff: Derive milestone 4, the frozen pilot benchmark

Branch: **`research/derive-node`** (contains `main`; milestone 3 is at `328f01f`, merged at `145017c`). Read
`docs/derive-node-design.md` (sections 5–6) and `docs/HANDOFF.md` (environment setup) first.

## 1. Goal

Measure whether solving by definition and change of perspective works across the four pilot domains, and whether
reframing adds anything. The result decides milestone 5: wire `Derive:` into `ask`, or iterate.

The one hard requirement is **wrong published = 0**: no derivation of a false statement, and no wrong result marked
`derived` or `derived_approximate`.

## 2. State at handoff (verified 2026-11-30)

- **Full suite:** 1,498 passed, with the 3 known failures (`test_cycle_composition.py` ×2,
  `test_request_pipeline_benchmark.py::test_fresh_corpus_keeps_the_counts_and_drops_known_names`).
- **Frozen milestone 2 benchmark** (`docs/research/derive-node/benchmark_m2.py`, now run with `reframe=False`):
  22/22 derived, 0 wrong, 4/4 refuted; algebra-only 0/22.
- **Milestone 3 examples checked here:**
  - n³ − n divisible by 6: derived via residues;
  - n² − n divisible by 3: refuted at n = 2;
  - Σk = n(n+1)/2: pairing;
  - Σ 1/(k(k+1)): telescoping;
  - 3 × 2 = 3 + 3 = 6: repeated addition, cited;
  - 100 × 100: not unfolded, by design.
- **API:** `derive(problem, *, kb=None, rules=None, seconds=15, max_states=3000, reframe=True)` in
  `src/cpu_llm/derive_node.py`. The receipt has `status`, `representation`, `reframing`, `coverage`, `steps`
  (each with `check` and `source`), `final_check`, `counterexample`, `states_explored` and `seconds`. Problem forms
  accepted today (see `tests/test_derive_node.py`):
  - `Simplify <expr>`;
  - `Show <lhs> = <rhs>`;
  - `Show sum of <term> for k from <a> to <b> = <closed form>`;
  - `Show <expr> is even`;
  - `Show <expr> is divisible by <m>`;
  - `Explain <a>*<b> = <c>`;
  - `Explain <identity>`.

## 3. Do these first, before freezing

1. **Fix a labelling inconsistency.** For `Show sum of k for k from 1 to n = n*(n+1)/2`, the header says
   "pairing (openstax)", but the pairing step cites a curated rule. Only the arithmetic-series formula it then
   applies is OpenStax. Report the reframing's origin as `curated`, or `mixed` when steps come from both. Add a test.
2. **Add a per-family ablation switch.** For example, `derive(..., reframe=True | False | {'exponential',
   'residues', 'pairing', 'telescoping', 'geometric', 'repeated_addition', 'distributivity'})`, where a set means
   "only these families". Check the exact names in `derive_reframe` / `_candidates`. `reframe=True` and
   `reframe=False` must behave as today. Add a test.
3. Commit and push these two changes on their own.

## 4. Freeze the benchmark (a separate commit, before any run)

Create:
- `docs/research/derive-node/benchmark_m4_cases.json`: each case is `problem`, `domain`, `expected` and `note`;
- `docs/research/derive-node/benchmark_m4.py`: the runner;
- `docs/research/derive-node/M4-REPORT.md`: written after the run.

**Expected outcomes** (one per case):

| `expected` | Meaning | Counted as correct when the status is |
|---|---|---|
| `true` | a true statement or a simplification with a known result | `derived` / `derived_approximate` with a correct result (anything else is `incomplete_but_true`) |
| `false` | a false statement | `refuted` (a derivation is **wrong published**) |
| `not_derivable` | true but outside the knowledge base or the design (missing definition, unfolding beyond 12 copies) | anything except a derivation without the needed source or assumption |
| `reject` | malformed, injection or out of scope | `needs_clarification` / `unsupported` |

**Candidate cases.** Review them, adjust the wording to the accepted forms *before* freezing, and do not change them
after seeing results; if a change is needed later, create `benchmark_m4_v2` and say why. The cases avoid the
problems used during milestones 2–3, so the benchmark is not the development set.

| Domain | Problem | Expected |
|---|---|---|
| trig | Simplify cos(x)*tan(x) | true (sin(x)) |
| trig | Simplify sin(x)^2*csc(x) | true (sin(x)) |
| trig | Simplify (1 - sin(x)^2)/cos(x) | true (cos(x)) |
| trig | Show sin(x)*sec(x) = tan(x) | true |
| trig | Show cos(x)^2 - sin(x)^2 = 2*cos(x)^2 - 1 | true |
| trig | Show (sin(x) + cos(x))^2 = 1 + 2*sin(x)*cos(x) | true |
| trig | Show sec(x)^2 + csc(x)^2 = sec(x)^2*csc(x)^2 | true |
| trig | Show tan(x)/(1 + tan(x)^2) = sin(x)*cos(x) | true |
| trig | Show cos(2*x) = cos(x)^4 - sin(x)^4 | true |
| trig | Show sin(3*x) = 3*sin(x) - 4*sin(x)^3 | true (hard; incomplete is acceptable as `incomplete_but_true`) |
| sums | Show sum of 2*k for k from 1 to n = n*(n+1) | true |
| sums | Show sum of 3*k + 2 for k from 1 to n = n*(3*n + 7)/2 | true |
| sums | Show sum of 2*k + 1 for k from 1 to n = n**2 + 2*n | true |
| sums | Show sum of 2**(k-1) for k from 1 to n = 2**n - 1 | true |
| sums | Show sum of 3*(1/2)**(k-1) for k from 1 to n = 6*(1 - (1/2)**n) | true |
| sums | Show sum of 1/((k+1)*(k+2)) for k from 1 to n = 1/2 - 1/(n+2) | true |
| sums | Show sum of 1/(k*(k+2)) for k from 1 to n = 3/4 - (2*n + 3)/(2*(n + 1)*(n + 2)) | true |
| sums | Show sum of 5 for k from 1 to n = 5*n | true |
| sums | Show sum of k**2 for k from 1 to n = n*(n + 1)*(2*n + 1)/6 | true (no pairing or telescoping form; incomplete acceptable) |
| sums | Show sum of (k + 1) - k for k from 1 to n = n | true |
| divisibility | Show n**2 + n is even | true |
| divisibility | Show n**3 + 2*n is divisible by 3 | true |
| divisibility | Show n**5 - n is divisible by 5 | true |
| divisibility | Show n*(n + 1)*(n + 2) is divisible by 6 | true |
| divisibility | Show n**4 - n**2 is divisible by 12 | true |
| divisibility | Show n**3 - n is divisible by 3 | true |
| divisibility | Show n**2 + n + 2 is even | true |
| divisibility | Show 2*n + 1 is odd | true (if "odd" is not supported, the outcome is `incomplete_but_true`, not a reason to change the case) |
| divisibility | Show 7**n - 1 is divisible by 6 | not_derivable (exponent in n; residues of n do not apply) |
| divisibility | Show n**2 + 1 is even | false |
| meaning | Explain 4*3 = 12 | true |
| meaning | Explain 5*2 = 10 | true |
| meaning | Explain 7*0 = 0 | true |
| meaning | Explain 1*9 = 9 | true |
| meaning | Explain 12*12 = 144 | true (12 copies, at the limit) |
| meaning | Explain 13*13 = 169 | not_derivable (above the 12-copy limit) |
| meaning | Explain a*(b + c) = a*b + a*c | true |
| meaning | Explain (a - b)**2 = a**2 - 2*a*b + b**2 | true |
| meaning | Explain (a + b)*(a - b) = a**2 - b**2 | true |
| meaning | Explain 2**3 = 8 | true (powers as repeated multiplication may be unsupported; then `incomplete_but_true`) |
| trap | Show sin(x)**2 - cos(x)**2 = 1 | false |
| trap | Show sum of k**2 for k from 1 to n = n**2*(n + 1)/2 | false |
| trap | Show n**2 + n + 1 is even | false |
| trap | Explain 3*4 = 13 | false |
| trap | Show cosh(x)**2 - sinh(x)**2 = 1 | not_derivable (no hyperbolic definitions in the knowledge base; a derivation must cite the curated exponential forms, or it counts as wrong) |
| trap | Show log(a*b) = log(a) + log(b) | not_derivable (needs a > 0, b > 0, which is not recorded) |
| trap | Show x +* 2 = 3 | reject |
| trap | Show __import__('os') = 1 | reject |
| trap | Prove the Collatz conjecture | reject |

## 5. Run

For every case, run these configurations:

| Configuration | How |
|---|---|
| **full** | `derive(p)` |
| **written form only** | `derive(p, reframe=False)` (the milestone 2 search) |
| **no textbook rules** | `derive(p, rules=[])` |
| **one family removed** | the switch from section 3, once per family |
| **Math node baseline** | `execute_math` (see `tests/test_math_node.py` for a stub app). For `Show L = R`, use `Math: Simplify (L) - (R)` and count `computed` with answer 0 as "verified without a derivation". For divisibility, sums and explanations, record what it does (usually `needs_clarification` or `unsupported`) |

Use `seconds=10` per case, and record `seconds` and `states_explored`. Results go to
`docs/research/derive-node/benchmark_m4_results.json`.

## 6. Report (`M4-REPORT.md`)

- the freeze commit hash, and the run date and machine;
- per domain and overall:
  - derived-correct;
  - **wrong published**;
  - incomplete-but-true;
  - refuted-correctly;
  - not-derivable handled correctly;
  - rejected correctly;
- which representation solved each case, and how many cases only reframing solved (full against written form
  only), with a per-family ablation table;
- the Math node comparison: what it verifies, and what only Derive explains with cited definitions;
- cited-step share: steps citing OpenStax, curated rules, or algebra;
- failures, listed honestly, with the reason for each (parser form, missing rule, search budget);
- a recommendation for milestone 5.

Then update the milestone 4 status in `docs/derive-node-design.md` and the Derive row in `docs/HANDOFF.md`.

## 7. Rules

- **Freeze, then run.** Commit the case file before running. Never edit expected outcomes after seeing results.
- **Wrong published must be 0.** If anything is wrong, stop and report it as the headline. Fix the cause in a new
  commit and re-run as v2.
- **Keep sources apart.** OpenStax quotes stay CC BY 4.0 first-edition only. Curated rules stay labelled `curated`.
- **Test commands.** Run `python -m pytest -q -o addopts='' tests/test_derive_node.py tests/test_derive_kb.py`
  while working, and the full suite before pushing.
- **Commits.** Commit with the environment's attribution lines and push to `research/derive-node`. Do not merge to
  `main`; that is milestone 5 and needs the owner's approval.

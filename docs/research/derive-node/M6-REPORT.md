# Derive milestone 6: proof methods, frozen benchmark report

**Question:** can the Derive node prove classical theorems that need a proof method, not just rewriting and residue
case splits? The methods are induction, a prime parameter, and contradiction. The theorems are textbook results, not
open problems: Fermat's little theorem, Euclid's infinitude of primes, the irrationality of √2.

**Answer:** yes, within each method's schema, with **0 wrong published**:
- 19 of 20 true theorems derived;
- 11 of 11 false variants refuted with a counterexample;
- 3 of 3 open or out-of-reach claims withheld;
- 1 of 1 rejected.

Without the proof methods, the same engine derives 1 of 20.

> **Headline regression finding:** with proof methods on, the **frozen milestone-4 scorer** counts **19 cases as
> `wrong_published`** (54 case-configuration pairs). On inspection, none is a false statement or a wrong result:
> - 18 are true statements with the correct result. The milestone-4 scorer accepts only `final_check` values of
>   `exact` or `numeric`, and induction receipts carry the new value `with_lemmas`.
> - 1 (`Show 7**n - 1 is divisible by 6`) was frozen in milestone 4 as `not_derivable`, because residues cannot prove
>   it. Induction now proves it for n ≥ 0, and states that domain as an assumption.
>
> With `proofs=False`, all 59 changed case-configuration pairs return exactly to the recorded milestone-4 outcomes.
> Section 6 has the details. How to score this is the owner's decision; the frozen milestone-4 labels and scorer
> were not changed.

| Item | Value |
|---|---|
| Cases | `benchmark_m6_cases.json`, 35 cases, frozen at `c474f4c` before any proof code (sha256 `b5d8910b…`) |
| Code | `src/cpu_llm/derive_proof.py`, committed at `b618c49` before the run |
| Run | 2026-12-01, cloud container (x86_64, Python 3.13), `seconds=10` per call, one run |
| Results | `benchmark_m6_results.json` |
| Runner | `benchmark_m6.py` |

The expected labels were checked numerically before freezing, which checks the labels, not the engine. The tests in
`tests/test_derive_proof.py` use separate development examples, so the benchmark was not the development set.

## 1. Results

| Configuration | Derived (of 20 true) | Wrong published | Refuted (of 11 false) | False not refuted | Not derivable handled (of 3) | Rejected (of 1) |
|---|---|---|---|---|---|---|
| **full** | **19** | **0** | **11** | 0 | 3 | 1 |
| no proof methods | 1 | 0 | 5 | 6 | 3 | 1 |
| without induction | 9 | 0 | 10 | 1 | 3 | 1 |
| without prime parameter | 17 | 0 | 8 | 3 | 3 | 1 |
| without contradiction | 13 | 0 | 9 | 2 | 3 | 1 |

Each removed method loses exactly the cases of its own family; no method depends on another. The one theorem derived
without proof methods is the geometric sum `sum of 2**k = 2**(n + 1) - 1`, which the existing geometric-series rule
already proves.

## 2. By method

**Induction.** 10 of 10 true derived, 5 of 5 false refuted.
- Sum identities: Σk², Σk³ (Nicomachus) and Σk(k + 1). The step C(n + 1) − C(n) = T(n + 1) is checked exactly.
  Σk² was incomplete in milestone 4.
- Exponential divisibility: 7ⁿ − 1 by 6, 4ⁿ − 1 by 3, 5ⁿ − 2ⁿ by 3, 11ⁿ − 6 by 5, 3²ⁿ − 1 by 8, 6ⁿ − 5n − 1 by 25,
  and 2ⁿ by 4 for n ≥ 2. The method finds c with E(n + 1) = c·E(n) + F(n), where F(n) is a multiple of m with
  integer coefficients, and checks each identity exactly. Coverage is stated as "every integer n ≥ n₀".
- False claims, each refuted at the first failing value:
  - the base-case trap `2**n is divisible by 4`, whose inductive step holds, refuted at n = 0;
  - `7**n - 1 … for n >= -1`, refuted at n = −1, where the value is not an integer;
  - a wrong Σk³ formula, 3ⁿ − 1 by 4, and 5ⁿ + 1 by 6.

**A prime parameter.** 2 of 2 true derived, 3 of 3 false refuted.
- **binomial(p, k) is divisible by p** (0 < k < p, p prime):
  - k·C(p, k) = p·C(p − 1, k − 1) is checked exactly by SymPy;
  - p does not divide k (a stated inference);
  - Euclid's lemma (curated) finishes the proof.
- **Fermat's little theorem, aᵖ − a divisible by p, for every prime p and every integer a:**
  - the lemma above, then induction on a;
  - the binomial theorem (curated); the end terms are checked symbolically, and the expansion is checked exactly
    for p = 2..15;
  - negative a as two cases: p = 2 by residues, and odd p with (−b)ᵖ = −bᵖ checked exactly.
- Refuted:
  - aᵖ − a for every integer p ≥ 2, at p = 4, a = 2 (14);
  - a^(p−1) − 1, at p = 2, a = 0 (it needs gcd(a, p) = 1);
  - binomial(n, k) divisible by n, at n = 4, k = 2.

**Contradiction.** 6 of 7 true derived, 2 of 2 false refuted, and π withheld.
- **Infinitely many primes (Euclid):**
  - N = p₁⋯pᵣ + 1 leaves remainder 1 on division by each pᵢ (checked);
  - N > 1 has a prime factor (curated lemma);
  - so that prime is new. The receipt includes 30031 = 59 · 509 to show N need not be prime.
- **√2, √3, √30:** descent. "m divides x² implies m divides x" is **proved inside the engine by checking every
  residue mod m**, so the only curated lemma is lowest terms.
- **√12:** first reduced to 2·√3 (exact), then the same descent.
- **∛2:** compares the exponent of 2 on both sides of x³ = 2y³, using unique factorization (curated).
- Refuted: √16 = 4 and ∛8 = 2.
- **√2 + √3: incomplete.** The method covers one root of an integer. A proof needs squaring to 5 + 2√6 and then √6,
  a composition the engine does not make. This is acceptable under the frozen label.
- **π: withheld,** correctly; its irrationality needs analysis.

**Open-problem traps.** Withheld or rejected:
- "infinitely many primes p with p + 2 prime" stays incomplete, because Euclid's construction does not apply to a
  qualified set;
- Goldbach in words gets `needs_clarification`;
- "Prove the Riemann hypothesis" is rejected.

## 3. What the proofs rest on

Across the 19 derivations there are 118 steps:

| Check | Steps | Meaning |
|---|---|---|
| exact | 54 | a SymPy identity or an integer computation |
| residues | 9 | an exhaustive check over residue classes |
| assumption | 17 | an induction hypothesis or the assumption of a proof by contradiction |
| lemma | 28 | a named, curated lemma the engine does not prove |
| logic | 10 | a short inference stated in words, not machine-checked |

Curated lemmas used (receipts where each appears):

| Lemma | Receipts |
|---|---|
| induction principle | 11 |
| lowest terms | 5 |
| finite-sum step | 3 |
| binomial definition | 2 |
| binomial coefficients are integers | 2 |
| Euclid's lemma | 2 |
| binomial theorem | 1 |
| every n > 1 has a prime factor | 1 |
| unique factorization | 1 |

Every lemma receipt is labelled `curated`, and `final_check` is `with_lemmas` whenever one is used. The OpenStax
definitions of prime number, prime factorization and divisibility are cited where they apply. The induction
principle and the binomial theorem are **not** in the extracted OpenStax first-edition modules.

## 4. Honest limits

- **Schemas, not discovery.**
  - Induction and the root methods are general within their form: any modulus, any integer exponential base, any
    radicand.
  - The prime-parameter proofs cover two shapes, binomial(p, k) and aᵖ − a.
  - Euclid's construction is built in.
  - The engine did not invent these arguments; it checks their steps.
- **"Logic" steps are not machine-checked.** For example, "0 < k < p, so p does not divide k". They are short and
  stated, but they are trust points.
- **Lemmas are cited, not proved.** Euclid's lemma, unique factorization and the binomial theorem are textbook
  results, and the engine relies on them.
- **No open problem moves.** The traps confirm the engine does not overreach. Twin primes and Goldbach have no
  construction or reduction here.

## 5. Regression checks

- **Frozen milestone-2 benchmark:** unchanged at 22/22 derived, 0 wrong, 4/4 refuted; algebra-only 0/22.
- **Frozen milestone-4 benchmark:** see section 6.
- **Derive tests:** 37 passed (`tests/test_derive_proof.py`, `tests/test_derive_node.py`, `tests/test_derive_kb.py`).
  Two milestone-3 tests now pin `proofs=False`, because induction legitimately proves what they asserted reframing
  alone cannot.

## 6. Milestone-4 re-run with proof methods on

Re-run of `benchmark_m4.py` with the default `proofs=True`. Every case-configuration pair against the recorded run:

| Change | Pairs | Cases | Why |
|---|---|---|---|
| `incomplete_but_true` → `wrong_published` | 44 | 18 true statements | Induction now derives the sums and divisibility claims in configurations where reframing was removed (`written`, `without_pairing`, `without_residues`, and others). Σk² is derived in every configuration. Each result equals the claimed closed form, but `final_check` is `with_lemmas`, which the frozen scorer does not accept |
| `not_derivable_handled` → `wrong_published` | 10 | `Show 7**n - 1 is divisible by 6` | Frozen as not derivable ("residues of n do not apply"). Induction proves it for every integer n ≥ 0, recorded in `assumptions`. For negative n, 7ⁿ − 1 is not an integer |
| `false_not_refuted` → `refuted_correctly` | 5 | n² + 1 even, n² + n + 1 even, a wrong Σk² formula | The induction pre-check finds the counterexample when reframing is removed |
| `derived_correct` → `incomplete_but_true` | 9 | sec² + csc² = sec²·csc² | The 10-second budget on this machine, as in the earlier independent check. Not a proof-method change |

**Control:** for all 59 proof-method pairs, `derive(..., proofs=False)` with the same configuration gives exactly the
recorded milestone-4 outcome. The milestone-4 engine is unchanged; only the new methods add derivations.

**Mathematical correctness of the 19:**
- Every sum receipt's result equals the claimed closed form. The base case and the step C(n + 1) − C(n) = T(n + 1)
  are checked exactly.
- Every divisibility receipt checks its base case and step exactly.
- The only domain restriction is n ≥ 0 for 7ⁿ − 1, and it is stated.

**Options for the owner** (not done here, because changing a frozen scorer after seeing results needs a declared v2):
1. **`benchmark_m4_v2`** scores `with_lemmas` as published with cited lemmas. Under that rule the 18 count as
   `derived_correct`. `7**n - 1` stays a documented label conflict, or is re-labelled `true (n >= 0)` with the reason
   given.
2. **Keep induction as a fallback only when reframing is on.** `reframe=False` would then mean "no change of method"
   again, and the milestone-4 ablations would reproduce exactly. `7**n - 1` would still differ in the full
   configuration.
3. **Require an explicit domain** ("for n >= 0") before induction proves an exponential claim. That reproduces
   milestone 4 on `7**n - 1`, but milestone-6 cases 5–8, 10 and 11 would then become incomplete.

## 7. Recommendation

1. **Milestone 5:** wire `Derive:` into `ask`, including `checked`, `with_lemmas` and the proof receipts. Strict mode
   should publish only receipts with no `logic` steps and no curated lemmas, or should list them.
2. **Prove the lemmas inside the engine,** in this order:
   - Euclid's lemma, from Bézout's identity;
   - "every n > 1 has a prime factor", by strong induction;
   - the binomial theorem, by induction with Pascal's rule.
   Each one moves trust points from `lemma` to `exact`.
3. **Compose methods.** √2 + √3 needs "square, isolate, reduce to √6". That composition is the next real step towards
   finding arguments rather than checking them.

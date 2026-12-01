# Open problems through the Derive node (2026-12-01)

**Question:** what does the Derive node produce when it is pointed at famous open problems (Riemann, Goldbach, twin
primes, Collatz, odd perfect numbers)?

**Answer:** it proves none of them, and nothing it publishes claims to. What it can do, once a problem is translated
into its forms:

- prove classical **lemmas** inside each problem for every integer, by residues;
- **refute** false prime-generating claims with a counterexample;
- **check finite ranges** exactly, with a receipt that says it covers only that range.

The script is `open_problems.py` (run it from the repository root).

## 1. First attempt: the problems as written

Every problem written in words or with undefined names (`zeta`) returned `needs_clarification`. The Math node
returned `unsupported`, by design: it refuses prove/conjecture requests for Riemann, Collatz, Goldbach and twin
primes. The residue limit of 12 also blocked the known theorems n⁵ − n ≡ 0 (mod 30) and n⁷ − n ≡ 0 (mod 42), and
the refutation of "n² + n + 41 is divisible by 41".

## 2. Changes made for this run

| Change | Before | After |
|---|---|---|
| Residue modulus | 12 or less | 100 or less; at most 1,000 residue cases per argument; the time budget applies |
| Variables in a residue proof | 1 | up to 3 (`modulus ** variables` ≤ 1,000) |
| Counterexample search | n = 0..35 | also every residue up to twice the modulus; every residue combination for several variables |
| Prime predicate | none | `Show <E> is prime`: refuted by a value that is not prime, otherwise `incomplete` |
| Finite checks | none | `Check <claim> for <n> from <a> to <b>`: `<E> is prime/even/odd/divisible by m`, `<L> = <R>`, and the named checks `Goldbach`, `Collatz`, `Robin` (new module `src/cpu_llm/derive_check.py`) |

New statuses: `checked` (every value in the range passed an exact test) and `checked_approximate` (a numerical
comparison, with its smallest margin reported). Both carry a coverage line that ends "this is not a proof for every
n".

## 3. Results

**Lemmas, proved for every integer by residues** (every case checked exactly):

| Problem | Lemma | Status |
|---|---|---|
| Known theorem | n⁵ − n is divisible by 30 (30 cases) | derived |
| Known theorem | n⁷ − n is divisible by 42 (42 cases) | derived |
| Twin primes | p(p + 2) + 1 = (p + 1)² | derived |
| Twin primes | (6k − 1)(6k + 1) + 1 is divisible by 36 | derived |
| Primes above 3 | (6k ± 1)² − 1 is divisible by 24 | derived |
| Goldbach | odd + odd is even (two variables, 4 cases) | derived |
| Collatz | n = 4k + 1 gives 3n + 1 divisible by 4, so the sequence drops below n | derived |
| Odd perfect numbers | every odd square is 1 mod 8 | derived |
| Fermat, n = 3 | n⁹ − n³ is divisible by 9 (cubes are 0, 1 or 8 mod 9) | derived |

**Refutations:**

| Claim | Counterexample |
|---|---|
| n² + n + 41 is divisible by 41 | n = 1 gives 43 |
| n² + n + 41 is prime (Euler's polynomial) | n = 40 gives 1681 = 41² |
| 2^(2^n) + 1 is prime (Fermat) | n = 5 gives 4294967297 = 641 × 6700417 |

**Finite checks** (one run on the cloud container):

| Check | Status | Time | Detail |
|---|---|---|---|
| n² + n + 41 is prime for n = 0 to 39 | checked | 0.001 s | all 40 values |
| Goldbach for even n = 4 to 10⁶ | checked | 0.3 s | the hardest case is 503222, needing the prime 523 |
| Collatz for n = 1 to 10⁶ | checked | 0.7 s | the longest run before falling below the start is 287 steps, at 626331 |
| Robin's inequality for n = 5041 to 10⁶ | checked_approximate | 2.5 s | tightest at n = 10080 (relative margin 1.4 × 10⁻²) |

The Goldbach and Collatz extremes match the published values (OEIS A025019 and A060412). Robin (1984) proved that
the Riemann hypothesis holds if and only if σ(n) < e^γ · n · log log n for every n > 5040. That makes the inequality
a Riemann-hypothesis check that reduces to integers, but a finite range is evidence, not a proof.

**Still refused, correctly:** a modulus above 100, and residue proofs needing more than 1,000 cases.

## 4. What this shows

- **The lemmas are the reachable part.** A residue proof works only for claims that depend on a finite pattern of
  remainders. The open problems are open because no such reduction is known. For example, the Collatz lemma shows
  that every n = 4k + 1 falls below itself; making that work for every residue class is the whole difficulty.
- **Finite checks are far behind the literature.** Goldbach has been verified to 4 × 10¹⁸ and Collatz to about
  2⁷¹ by distributed computation. The engine's checks are honest about their range, but they add no new evidence.
- **Translation is the key step.** Robin's inequality and the residue lemmas are reformulations: a change of
  representation that turns a statement about analysis or infinite sets into one about integers. That is the
  design's thesis at work. Choosing the reformulation was done by hand here.

## 5. Safety checks

- Frozen milestone-2 benchmark, re-run after the change: 22/22 derived, **0 wrong**, 4/4 refuted; algebra-only 0/22.
- Frozen milestone-4 benchmark, re-run after the change (49 cases, 10 configurations; the recorded results file is
  unchanged):
  - **0 wrong published** in every configuration;
  - every outcome matches the recorded run except `sec(x)**2 + csc(x)**2 = sec(x)**2*csc(x)**2`, which is
    `incomplete_but_true` here in each configuration. It ran out of its 10-second budget on this machine, as in the
    independent check before this change. It is trigonometry search, which this change does not touch.
- Full suite: 1,510 passed, with the 3 known failures (`test_cycle_composition.py` ×2,
  `test_request_pipeline_benchmark.py::test_fresh_corpus_keeps_the_counts_and_drops_known_names`).
- New tests in `tests/test_derive_node.py`:
  - false claims at larger moduli and with two variables are refuted;
  - the limits return `needs_clarification`;
  - range checks are refuted at the first failing value;
  - "Prove the Collatz conjecture" is still rejected.

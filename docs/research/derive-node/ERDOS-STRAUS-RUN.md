# LLM-assisted Derive on an open problem: the Erdős–Straus conjecture

**Conjecture (open since 1948).** For every integer n ≥ 2 there are positive integers x, y, z with
4/n = 1/x + 1/y + 1/z.

**Result.** The conjecture is **not** proved here. CPU-LLM reports it as `open_problem`.

What the run did establish:
- **8 families derived.** Derive derived 8 polynomial identity families exactly. Each one proves the conjecture
  for a whole residue class of n.
- **Coverage computed.** Together the families cover every residue class mod 840 coprime to 840 except six:
  **1, 121, 169, 289, 361, 529**. The coverage was computed from the derived families, not claimed by the model.
  It matches Mordell's classical result (1967): these six classes are squares mod 840, and no polynomial identity of
  this kind can cover them.
- **False proposals caught.** A false proposal for the hard class n ≡ 1 (mod 840) was refuted with a
  counterexample, and nothing was claimed for it.
- **Exhaustive search, as evidence only.** An explicit solution was found for every n ≤ 100,000, and for all
  20,513 primes below 10^7 in the six open classes, each checked in exact fractions. The literature already
  reports checks far beyond this (to about 10^17); our check is a sanity check of the pipeline, not new evidence.

## How the run worked

1. **Routing.** "Prove the Erdős–Straus conjecture" was routed by the Meta-Orchestrator to
   `symbolic.llm_derive`. The name matches the open-problem list, so the problem can never be marked derived.
2. **Proposals.** Claude acted as the external model (`math_reformulator` role). It proposed one identity per
   residue class, found with a search helper (`tools/research/erdos_straus/search_families.py`).
   - The search form: x = (n + a)/4, then a/(n·x) is split as 1/y + 1/z through a divisor u of (n·x)².
   - x, y and z must be polynomials in k with integer coefficients, positive for k ≥ 0.
3. **Checking.** Derive checked each identity on its own (exact rational-function equality). The model's role
   labels were not used.

| Class | Identity (n = M·k + r) | Derive |
|---|---|---|
| n ≡ 3 (mod 4) | 4/n = 1/(k+1) + 1/(4k²+7k+4) + 1/((k+1)(4k+3)(4k²+7k+4)) | derived, exact |
| n ≡ 5 (mod 8) | 4/n = 1/(2(k+1)) + 1/(2(k+1)(8k+5)) + 1/((k+1)(8k+5)) | derived, exact |
| n ≡ 5 (mod 12) | 4/n = 1/(3k+2) + 1/((k+1)(12k+5)) + 1/((k+1)(3k+2)(12k+5)) | derived, exact |
| n ≡ 13 (mod 20) | 4/n = 1/(5(k+1)) + 1/(5(3k+2)(20k+13)) + 1/(5(k+1)(3k+2)) | derived, exact |
| n ≡ 17 (mod 20) | 4/n = 1/(5(k+1)) + 1/(10(k+1)(20k+17)) + 1/(2(k+1)(20k+17)) | derived, exact |
| n ≡ 13 (mod 28) | 4/n = 1/(7k+5) + 1/(2(2k+1)(7k+5)) + 1/(2(2k+1)(7k+5)(28k+13)) | derived, exact |
| n ≡ 17 (mod 28) | 4/n = 1/(7k+6) + 1/((k+1)(28k+17)) + 1/((k+1)(7k+6)(28k+17)) | derived, exact |
| n ≡ 33 (mod 56) | 4/n = 1/(2(7k+5)) + 1/(2(k+1)(56k+33)) + 1/((k+1)(7k+5)(56k+33)) | derived, exact |
| n = 2, 3, 5, 7 | 4/2 = 1 + 1/2 + 1/2; 4/3 = 1 + 1/4 + 1/12; 4/5 = 1/2 + 1/4 + 1/20; 4/7 = 1/2 + 1/15 + 1/210 | derived, exact |
| n ≡ 1 (mod 840), false guess | 4/n = 1/(210k+1) + 1/(840k+1) + 1/((210k+1)(840k+1)) | **refuted** at k = 2 |

## What follows, and what does not

- **Reduction to primes (not checked by Derive).** If 4/p = 1/x + 1/y + 1/z, then 4/(pm) = 1/(mx) + 1/(my) + 1/(mz).
  So the conjecture holds for n whenever it holds for a prime factor of n. This is a standard one-line argument;
  Derive did not check it.
- **What the families and the reduction give.** The conjecture holds for every n with a prime factor in 2, 3, 5,
  7 or in a covered class.
- **What stays open.** Integers all of whose prime factors are ≡ 1, 121, 169, 289, 361 or 529 (mod 840). This is
  where the conjecture has stood since Mordell. Nothing in this run narrows it further. Polynomial identities of
  this kind cannot cover square classes, so closing it needs a different idea.
- **Knowledge-base gaps named by the model:** Egyptian fraction, unit fraction, quadratic residue. The Derive
  knowledge base has no definitions for them; the identities were proved by algebra steps alone.

## Reproduce

```bash
python tools/research/erdos_straus/search_families.py families.json   # proposer side (slow: about 10 minutes)
python tools/research/erdos_straus/check_solutions.py all 100000      # evidence: every n <= 100,000 (about 12 s)
python tools/research/erdos_straus/check_solutions.py hard 10000000   # evidence: hard-class primes < 10^7 (about 30 s)
pytest tests/test_derive_assist.py -k erdos_straus                     # Derive checks the families
```

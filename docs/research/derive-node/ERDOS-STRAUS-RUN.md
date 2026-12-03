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

## Round 2: where it failed, and what changed

We looked for the points where the process fell short and fixed what could be fixed. The conjecture is still
open.

### 1. Why the six classes cannot be reached by this method

The six classes are the squares mod 840: 1 = 1², 121 = 11², 169 = 13², 289 = 17², 361 = 19², 529 = 23². They are
exactly the squares of the units mod 840. Derive now proves each one (for example "Show 121 is a quadratic residue
mod 840", with witness x = 11).

Mordell's obstruction is now in the knowledge base as a cited result, labelled "not re-proved here": no
polynomial identity of this kind exists for a residue class that is a square mod its modulus. So the first run did
not fail by missing an identity; the method itself cannot cover those classes.

### 2. Going past modulus 840

A hard prime p can still be covered modulo a larger M if p is a non-residue modulo some prime q dividing M.
`tools/research/erdos_straus/extend_families.py` searches M = 4q, 8q and 24q for primes q = 11…97. It found
**57 more families, and Derive derived all 57 exactly**. Only derived families are counted.

| Hard-class primes below 10^7 (Mordell's six classes) | Covered |
|---|---|
| 8 families mod divisors of 840 | 0 of 20,513 |
| + 57 families, q ≤ 97 | 18,057 of 20,513 (88%) |

The 2,456 left start 2521, 3361, 18481, 19441, … Each is a square modulo every q used. More moduli shrink the
remainder, but by Mordell's obstruction no finite list of identities covers every prime: by Dirichlet's theorem,
infinitely many primes are squares modulo all of them. Every n ≤ 10^5, and every hard-class prime below 10^7, still
has an explicit solution by direct search (evidence only).

### 3. A second failure: the shape of our proposals

Families appeared almost only for q ≡ 3 (mod 4): 11, 19, 23, 31, 43, 47, 59, 67, 71 and 79. Apart from two classes
at 13, none appeared for q ≡ 1 (mod 4): 17, 29, 37, 41, … This is a limit of the proposer's shape, not of Derive.
The shape is x = (n + a)/4, with the remainder split through u = c·{1, n, x, nx, n², x²}. Other known shapes,
such as the Type I and Type II parametrisations in the literature, are the next thing to propose.

### 4. Knowledge-base audit (`cpu_llm.derive_kb.audit_kb`)

Every entry was re-checked instead of trusting its stored check.
- **No stored value was wrong**, but two rules were incomplete. (a**m)**n = a**(m*n) and (a*b)**m = a**m*b**m
  hold only for a, b > 0 or integer exponents. The build had sampled positive points only, and Derive then published
  "Show sqrt(a**2) = a" as `derived_approximate`, which is false for a < 0.
- **Fixed:**
  - The rules carry their conditions and are not used for rewriting.
  - Derive's step checker and counterexample search also sample negative values, so both statements are now
    refuted with counterexamples.
- **Other defects:**
  - 30 concept names were table captions ("Table labeled …", "… with three cells"); they are now terms, with the
    extracted text kept in `concept_raw`.
  - One duplicate is marked.
  - 79 formulas shown in tables or display equations have no surrounding sentence. They are now labelled
    `formula_only`, and the formula itself is the citation.
- **New curated entries:** unit fraction, Egyptian fraction, quadratic residue, the multiples lemma
  (4/(mn) from 4/n), and Mordell's obstruction. With these, the Erdős–Straus run reports no missing concepts.

## Round 3: Math, Derive and the model in one loop

The loop now has three parts: the model proposes, the Math node computes (`cpu_llm.math_probe`), and Derive
proves. Claude acted as the model; its policy is written down in
`tools/research/erdos_straus/combined_run.py`, and it sees only what the loop sends back. The full receipt is in
[erdos_straus_combined_run.json](erdos_straus_combined_run.json). Time: about 190 s on 4 CPU cores.

| Round | Proposed | Checked by | Result |
|---|---|---|---|
| 1 | solutions for the hard-class primes up to 2·10^6 | Math node | 4,519 of 4,519 have an explicit solution (evidence) |
| 1 | hard-class primes below 10^7 outside the 65 derived class families | Math node | 2,456; their residues mod q = 101…197 are spread evenly |
| 2 | 4/n with n = 4amk − 4a − m = 1/(a(mk−1)) + 1/(ak·n) + 1/(ak(mk−1)·n) | Derive | **derived, exact** |
| 2 | the same with mk + 1 (a sign error, sent on purpose) | Math node | **false** at a = m = k = 1; never sent to Derive |
| 2 | "Every prime is of the form 4amk − 4a − m" | Derive | not in the grammar (an over-claim, sent on purpose) |
| 2 | hard-class primes below 10^7 that the three-parameter form does not represent | Math node | 2: 2521 and 66529 |
| 3 | 4/n with n = (4uvw − 1)j − 4v²w = 1/(vw(uj−v)) + 1/(uvw·n) + 1/(uw(uj−v)·n) | Derive | **derived, exact** |
| 3 | the same coverage with both forms | Math node | **0 of 20,513** |

**What changed.** Round 1 showed why more single-class families would not scale: one more class mod 4q covers
about 1/200 of the 2,456 remaining primes. The model switched to parametric identities, the Type II and Type I
shapes that round 2 of this report named as the next thing to try. Derive proves each as an identity in all of its
variables. The Math node then measures exactly which primes each one represents. Coverage counts only forms that
Derive derived in the same run.

| Hard-class primes below 10^7 | Not covered |
|---|---|
| 8 families mod divisors of 840 | 20,513 |
| + 57 class families, q ≤ 97 | 2,456 |
| two derived parametric identities (this round) | **0** |

So every prime below 10^7 has a solution given by a derived identity, either a class family or one of the two
forms, with parameters that the Math node found.

**What this is not.**
- **Not a proof.** It is a finite computation. Whether every prime is represented by one of these forms is
  essentially the conjecture itself, and Mordell's obstruction says no finite set of class families can cover
  every prime. The conjecture stays `open_problem`.
- **Not new mathematics.** These parametrisations are known (Elsholtz and Tao, 2013, call them Type I and Type
  II), and the conjecture has been checked far beyond 10^7 in the literature. What is new is that the system finds
  and uses them: the model proposes, the Math node tests and measures, and Derive proves, with each label coming
  from the part that checked it.

**A bug the combination found.** In the first run the model wrote the three-parameter form with a variable named
e. Derive's parser reads e as Euler's number, so the identity was derived with e = 2.718… It is true for every
value of e, but that is not what was proposed. The Math screen skipped the statement because it contained
exp(1), so it was not checked at integers. Now the prompt tells the model that e and I are constants, the screen
only skips real function calls, and the run uses a.

**Limit.** In this container Derive needs about 20 s and 40 s for the two identities. The orchestrated engine
gives each proposal 6 s, so a research run calls `assist(..., proposal_seconds=90)` directly.

## Reproduce

```bash
python tools/research/erdos_straus/search_families.py families.json   # proposer side (slow: about 10 minutes)
python tools/research/erdos_straus/check_solutions.py all 100000      # evidence: every n <= 100,000 (about 12 s)
python tools/research/erdos_straus/check_solutions.py hard 10000000   # evidence: hard-class primes < 10^7 (about 30 s)
python tools/research/erdos_straus/extend_families.py extended.json 10000000   # moduli up to 24*97 (about 20 min)
pytest tests/test_derive_assist.py -k erdos_straus                     # Derive checks the families
pytest tests/test_derive_kb_audit.py                                   # knowledge-base audit
python tools/research/erdos_straus/combined_run.py run.json 10000000   # round 3: model + Math node + Derive (about 3 min)
pytest tests/test_math_probe.py                                        # probes and the integer screen
```

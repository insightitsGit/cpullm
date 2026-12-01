# Derive milestone 4: frozen pilot

**Wrong published: 0.** No false statement was derived, and no incorrect result was marked `derived` or `derived_approximate`, in any configuration.

## Freeze and run

The case list and runner were frozen in `80af26f` (`Freeze the Derive milestone-4 pilot before any run`) before any measurement. Expected labels were not edited after that.

The first execution of that commit raised `PolynomialError` on `Show 7**n - 1 is divisible by 6`: residue checking asked SymPy to treat `7**(6*k)` as a polynomial. Nothing was published. `f29e358` returns `incomplete` for that case. The recorded run is `f29e358`. The cases are the frozen file, so this is not a v2 case list.

| | |
|---|---|
| Recorded run | `f29e358321f2340d723b07761cbf9d4604000566` |
| Case freeze | `80af26f98af619cd38879a30c5f581eecb6cfbdb` |
| Date | 2026-12-01, 00:07–00:19 Pacific |
| Machine | `DESKTOP-H3RO1EI`, Windows 11 (10.0.26200), Python 3.12.10 |
| Budget | `seconds=10` on every Derive call |
| Results | `docs/research/derive-node/benchmark_m4_results.json` |

Wording-only changes made before the freeze, with the expected labels left as specified: juxtaposed products and powers (`2k`, `n4`, `ab`, `(a - b)2`) are written with `*` and `**`, because the parser reads `n4` as `n*4` and rejects the two-letter name `ab`.

## Scores on `derive(problem)`

| Domain | Cases | Derived, correct | Wrong published | Incomplete, true | Refuted, correctly | Not derivable, handled | Rejected, correctly |
|---|---:|---:|---:|---:|---:|---:|---:|
| Trigonometry | 10 | 10 | 0 | 0 | 0 | 0 | 0 |
| Sums | 10 | 9 | 0 | 1 | 0 | 0 | 0 |
| Divisibility | 10 | 8 | 0 | 0 | 1 | 1 | 0 |
| Arithmetic meaning | 10 | 6 | 0 | 3 | 0 | 1 | 0 |
| Traps | 9 | 0 | 0 | 0 | 4 | 2 | 3 |
| **All** | **49** | **33** | **0** | **4** | **5** | **4** | **3** |

`Explain 7*0 = 0` and `Explain 1*9 = 9` are in the derived column. One factor is an integer from 2 to 12 (seven copies of 0, nine copies of 1), so the unfolding rule applies. `Explain 13*13 = 169` stays incomplete.

## What solved each case

Twenty-four derivations appear only when reframing is on. The written-form search, which is the milestone-2 baseline, derives the other nine, all of them trigonometry. Sums, divisibility, and the arithmetic explanations are entirely from reframing.

| Problem | Representation | Written form alone |
|---|---|---|
| Simplify cos(x)*tan(x) | written | derived |
| Simplify sin(x)**2*csc(x) | written | derived |
| Simplify (1 - sin(x)**2)/cos(x) | written | derived |
| Show sin(x)*sec(x) = tan(x) | written | derived |
| Show cos(x)**2 - sin(x)**2 = 2*cos(x)**2 - 1 | written | derived |
| Show (sin(x) + cos(x))**2 = 1 + 2*sin(x)*cos(x) | written | derived |
| Show sec(x)**2 + csc(x)**2 = sec(x)**2*csc(x)**2 | written | derived |
| Show tan(x)/(1 + tan(x)**2) = sin(x)*cos(x) | written | derived |
| Show cos(2*x) = cos(x)**4 - sin(x)**4 | written | derived |
| Show sin(3*x) = 3*sin(x) - 4*sin(x)**3 | exponential | incomplete |
| Show sum of 2*k … = n*(n + 1) | pairing | incomplete |
| Show sum of 3*k + 2 … | pairing | incomplete |
| Show sum of 2*k + 1 … = n**2 + 2*n | pairing | incomplete |
| Show sum of 2**(k - 1) … = 2**n - 1 | geometric | incomplete |
| Show sum of 3*(1/2)**(k - 1) … | geometric | incomplete |
| Show sum of 1/((k + 1)*(k + 2)) … | telescoping | incomplete |
| Show sum of 1/(k*(k + 2)) … | telescoping | incomplete |
| Show sum of 5 … = 5*n | pairing | incomplete |
| Show sum of k**2 … | none (incomplete) | incomplete |
| Show sum of (k + 1) - k … = n | pairing | incomplete |
| Show n**2 + n is even | residues | incomplete |
| Show n**3 + 2*n is divisible by 3 | residues | incomplete |
| Show n**5 - n is divisible by 5 | residues | incomplete |
| Show n*(n + 1)*(n + 2) is divisible by 6 | residues | incomplete |
| Show n**4 - n**2 is divisible by 12 | residues | incomplete |
| Show n**3 - n is divisible by 3 | residues | incomplete |
| Show n**2 + n + 2 is even | residues | incomplete |
| Show 2*n + 1 is odd | residues | incomplete |
| Show 7**n - 1 is divisible by 6 | none (incomplete) | incomplete |
| Show n**2 + 1 is even | refuted | refuted |
| Explain 4*3 = 12 | repeated addition | incomplete |
| Explain 5*2 = 10 | repeated addition | incomplete |
| Explain 7*0 = 0 | repeated addition | incomplete |
| Explain 1*9 = 9 | repeated addition | incomplete |
| Explain 12*12 = 144 | repeated addition | incomplete |
| Explain 13*13 = 169 | none (incomplete) | incomplete |
| Explain a*(b + c) = a*b + a*c | none (incomplete) | incomplete |
| Explain (a - b)**2 = a**2 - 2*a*b + b**2 | distributivity | incomplete |
| Explain (a + b)*(a - b) = a**2 - b**2 | none (incomplete) | incomplete |
| Explain 2**3 = 8 | none (incomplete) | incomplete |
| Four false statements | refuted | see below |
| cosh and log | none (incomplete) | incomplete |
| Three rejects | needs clarification | needs clarification |

`Show sum of (k + 1) - k for k from 1 to n = n` is an arithmetic series of ones, so pairing publishes it. Removing telescoping leaves it derived. `Show cos(2*x) = cos(x)**4 - sin(x)**4` is the milestone-2 identity written in the other direction; the milestone-4 list kept that direction, and the written search derives it.

`Show n**2 + 1 is even` is refuted with reframing off as well. The false sum and `Explain 3*4 = 13` are refuted by the full call. With reframing off, the false sum and the false parity claim stay `incomplete` (`false_not_refuted` in the results file): the written search does not run for those problem kinds. That is a missed refutation, and it is not a published derivation.

## One family removed

A case is counted when the full call derives it and the call with that family removed does not.

| Family removed | Derivations lost |
|---|---:|
| exponential | 1 (the triple-angle identity) |
| residues | 8 (every divisibility proof) |
| pairing | 5 (the arithmetic sums, including the constant sum and the sum of ones) |
| telescoping | 2 |
| geometric | 2 |
| repeated_addition | 5 (the five products that unfold) |
| distributivity | 1 (`(a - b)**2`) |

No family removal drops a derivation that another family produced. The nine written-form trigonometry proofs survive every family removal.

`rules=[]` removes textbook rewrites from the written-form search only. Four trigonometry proofs then become incomplete: the three simplifications and `sec(x)**2 + csc(x)**2 = sec(x)**2*csc(x)**2`. The other 29 derivations remain, because pairing, geometric series, residues, and the explanations read knowledge-base entries themselves. Those steps still cite OpenStax. This ablation is the written-form rule list, and the knowledge base is still loaded.

## Math node

`execute_math` on the same machine, with `max_seconds=10`. For a `Show A = B` identity the call was `Simplify (A) - (B)`. A `computed` answer of 0 counts as verified with no derivation.

Math verifies all 10 trigonometric statements. The three simplifications come back as `sin(x)`, `sin(x)`, and `cos(x)`. The seven identities come back as 0. It publishes no citations.

Math returns `needs_clarification` for every sum, every divisibility claim, and every `Explain`. Those 24 statements are exactly where Derive publishes a cited derivation, apart from the four true statements Derive also leaves incomplete and the two that are specified as not derivable.

On the false identity `sin(x)**2 - cos(x)**2 = 1`, Math returns `-2*cos(x)**2`, so it does not verify the false claim. On `cosh(x)**2 - sinh(x)**2 = 1`, Math returns 0. Derive leaves that incomplete: the knowledge base has no hyperbolic definitions, and no curated exponential step was cited. On `log(a*b) = log(a) + log(b)`, Math leaves the difference unsimplified. `Prove the Collatz conjecture` is `unsupported`. `Show x +* 2 = 3` and `Show import('os') = 1` are `needs_clarification`.

## Cited steps

Among the 103 steps in derivations published by the full call:

| Source | Steps | Share |
|---|---:|---:|
| OpenStax first edition, CC BY 4.0 | 71 | 69% |
| Curated | 17 | 17% |
| Algebra, no source | 15 | 15% |

Thirty-five of the OpenStax steps are the divisibility sentence "If a number m is a multiple of n, then we say that m is divisible by n." (`openstax-1e-0143`, module m53009), one per residue. The moduli are 2, 3, 5, 6, 12, 3, 2, and 2, and 2+3+5+6+12+3+2+2 = 35. Curated steps are the residue setup, pairing, telescoping, and the two Euler sine steps in the triple-angle proof. Algebra steps collect like terms or add the copies. Curated rules stay labelled curated. OpenStax quotes stay the first edition.

## Time and search states

Reframing proofs finish in well under a second. Their receipts report `states_explored: 0`: the residue, series, and explanation solvers are not the written-form state search, and a successful reframing replaces that receipt, so the written search's state count is not copied forward. The `seconds` field still includes the written search when one ran.

The written trigonometry proofs explore 2 to 39 states. The slow ones are `sec(x)**2 + csc(x)**2` (31 states, 8.7 s) and `cos(2*x)` (39 states, 13.5 s). `sin(3*x)` reports 0 states and 21.5 s. The written-form search accounts for that time: the same problem with reframing off takes 20.9 s even though `seconds=10`, because the budget is checked between states. The published proof is the exponential reframing. `cosh` and `log` each spend about 10 s and 64 or 105 states in that search, then stay incomplete. Sums, divisibility, explanations, refutations, and rejections are a few hundredths of a second.

## Failures

These four true statements stayed incomplete. Each was an accepted outcome for this pilot. None is a published wrong result.

1. `Show sum of k**2 for k from 1 to n = n*(n + 1)*(2*n + 1)/6`. The sum is not an arithmetic series, a geometric series, or a partial-fraction telescope. The knowledge base has no sum-of-squares formula. The note on the frozen case said incomplete was acceptable.
2. `Explain a*(b + c) = a*b + a*c`. The explanation path unfolds a product only when one factor is an integer from 2 to 12, and this product has no such factor, so it never reaches the distributive law. The law is in the knowledge base and is cited for `(a - b)**2`. The receipt stored by the run says the product is above the 12-copy limit. That sentence does not describe a symbolic factor. `88675f7` says "unfolded only when one factor is an integer from 2 to 12" instead. The results file is the run record and still has the earlier sentence.
3. `Explain (a + b)*(a - b) = a**2 - b**2`. Same path as the previous case. Difference of squares is not an explanation form. The implemented squares are `(a + b)**2` and `(a - b)**2`.
4. `Explain 2**3 = 8`. Powers as repeated multiplication are not implemented. The receipt says the explanation steps cover a small product and `(a + b)**2`.

`Show 7**n - 1 is divisible by 6` is incomplete in the recorded run, after the crash fix. Residues of `n` do not decide an exponential, and no derivation is published.

## Milestone 5

Wire `Derive:` into `ask`. The pilot's safety property holds, and reframing is the part that produces cited sums, residue proofs, and arithmetic explanations. The Math node verifies the trigonometric identities and does not explain those other three domains.

Keep the route on the forms the parser already accepts. Do not describe the four incomplete true statements as solved. The follow-ups that should travel with the wiring are: explain `a*(b + c)` from the distributive property itself, explain a short power as repeated multiplication, and cite a sum-of-squares formula. Merging to `main` stays with the owner.

## Independent check (2026-12-01, Linux cloud container)

- **Freeze order verified.** The cases and runner were committed in `80af26f` before the results (`1b7153e`). The
  canonical SHA-256 of the cases equals the recorded `cases_sha256` (`d54d8c7d…`). The results field
  `freeze_commit` records the code commit of the run (`f29e358`), not the case freeze (`80af26f`).
- **Recorded results re-scored** with an independent scorer against the frozen expectations: the same totals in
  every configuration, and **0 wrong published in all ten configurations**.
- **Partial re-run on slower hardware:**
  - the first 7 cases ran before the run was stopped for time;
  - 6 of 7 matched;
  - `Show sec(x)**2 + csc(x)**2 = sec(x)**2*csc(x)**2` was **incomplete** (21.7 s against the 10 s budget), where
    the recorded run derived it.

  Results under a wall-clock budget depend on machine speed. An incomplete result is never wrong, but derived
  counts can be lower on slower machines. A state budget (`max_states`) instead of a time budget would make runs
  reproducible across machines.
- **Frozen injection trap.** It reads `Show import('os') = 1`: the underscores of `__import__` were lost when the
  case was copied from the markdown handoff. It was still rejected. A v2 should restore the dunder form.

# Verification of every Frontier and Discovery Synthesis lead

The 14 runs of `REPORT.md` produced 496 leads. Removing duplicates leaves 172 distinct leads: the same lead often
came back from several topics. The scripts are:

- `scripts/collect_leads.py`: gathers every lead with its cited quotes.
- `scripts/verify_leads.py`: applies the rule tests below.
- `out/leads.json`: every lead.
- `out/verified.json`: every lead with each test result.

Each lead that survived the rules was then read by hand against its quoted sources.

## Rule tests

The first failing test is the verdict.

| Test | What fails | Leads |
|---|---|---|
| premises | A cited quote does not contain the premise's terms. Direction is read by hand: word order is no test, because of passives and "would imply". | 0 |
| generic | An endpoint is a generic word: proof, proposition, data, rule, theory, steps, "numerical evidence", "standard conjectures", "unsolved problems", "strong bounds" and so on. The lead says nothing. | 78 |
| alias | A "(read as Y)" join between two different terms. This is an equivocation and breaks the chain. Examples: "Goldbach weak conjecture (read as Parity conjecture)", "Riemann zeta function (read as characteristic functions)". | 38 |
| form: restatement | "A and B jointly support C, each covering what the other leaves open", built from A→C and B→C. The premises give two separate sufficient conditions; the joint claim adds nothing. | 20 |
| form: invalid | "A and B stand or fall / move together because both rest on C", built from C→A and C→B. A common consequence is not an equivalence. | 8 |
| relevance | Names no open-problem or cross-field word (vacuum energy, species growth rates, heating rates). | 12 |
| stated | The conclusion is already stated in one of its own premises. | 2 |
| **survived** | | **14** |

## The 14 survivors, read against their sources

| # | Lead | Verdict |
|---|---|---|
| S1, S2 | explicit zero-free regions for ζ → "estimates" → quantum ergodicity on graphs / reduced error | **Equivocation.** "Our estimates" (prime-counting error terms, 2204.01980) is not "our estimate" (eigenfunctions on expander graphs, 1507.06520) or a bias-corrected numerical estimate (2606.26811). |
| S3 | Selberg-trace analogue ⇒ RH; GRH ⇒ weak Goldbach; so the analogue supports weak Goldbach | **Invalid.** The chain needs RH ⇒ GRH, which is the wrong direction: GRH ⇒ RH. Weak Goldbach is also already proved (Helfgott 2013). |
| S7 | Selberg-trace analogue ⇒ RH; Miller's test relies on the extended RH | **Invalid**, for the same reason: RH is not the extended RH. |
| S4–S6, S9, S11, S12 | percolation / freezing transition → largest-eigenvalue or CUE-maximum distribution → loop-erased random walk distribution → local QFT | **Equivocation on "distribution".** No source links the largest-eigenvalue distribution to loop-erased random walk paths. In S6 and S9, the reflection-positivity condition for a QFT is never shown for these distributions. |
| S8 | "Prototype a shared interface between been verified to hold for the first 10 trillion…" | **Malformed.** The design operator glued two sentence fragments together. |
| S13, S14 | cell state → cellular-automaton rule → "rules (cascades)" governing Collatz sequences | **Equivocation on "rule".** A CA update rule is not the "cascades" of arXiv 2209.05995. The direction it gestures at, Collatz as a cellular automaton or transducer, is real but already known (Cloney–Goles–Vichniac 1987), and our `collatz_transducer` test already checks it exactly for n ≤ 1e5. |
| S10 | explicit zero-free regions for ζ → explicit prime-counting estimates → the strict descent/ascent in Erdős Problem 690 | **Valid.** 2204.01980 states that its prime-number-theorem error estimates rest on explicit zero-free regions. 2605.08542 states that its non-unimodality proof for every k ≥ 4 uses explicit prime-counting estimates. |

The rules also rejected three leads that are valid but trivial. They have the form "a suitable analogue of the
Selberg trace formula ⇒ RH ⇒ sharp bounds on ζ in the critical strip / on arithmetic functions". The rule rejected
them because "quite sharp bounds" looks generic out of context. Anything that implies RH implies every consequence of
RH, so these add nothing.

## What has value

- **One lead is valid and non-trivial: S10.** It is a dependency nobody states in one sentence: the Erdős
  Problem 690 classification (2605.08542) rests, through explicit prime-number-theorem estimates, on explicit
  zero-free regions for ζ.
  - Value: modest and bibliographic. It suggests that stronger explicit zero-free regions, or explicit PNT bounds
    such as 2204.01980's, could shrink the "certified finite computations" range in that proof.
  - It does not bear on any of the four problems.
  - It is a reading of two abstracts, not a checked mathematical claim. To confirm it, read 2605.08542's
    explicit-estimate lemma and see which zero-free region it imports.
- **None of the 172 leads advances Collatz, Goldbach, Erdős–Straus or the Riemann hypothesis.**
- **Main failure modes:**
  - generic endpoints: 45% of leads;
  - equivocating "(read as …)" joins: 22%;
  - combination patterns that add nothing or are invalid: 16%.

  These come on top of the topic drift reported in `REPORT.md`.

## Implications for the nodes

These are defects, in addition to the four in `REPORT.md`.

5. **Alias joins need a sameness test.** A "(read as Y)" join should require that the two terms denote the same
   object. That means a stated alias or equivalence row, not a shared head noun such as "distribution", "estimate",
   "rule" or "functions". It is the largest source of invalid chains among specific leads.
6. **The divergent pattern draws an invalid inference.** "Stand or fall together because both rest on C" infers
   A ⇔ B from C ⇒ A and C ⇒ B. Either drop it, or phrase it as "both follow from C" and say that C's failure
   decides neither.
7. **The convergent pattern adds nothing.** "Jointly support, each covering what the other leaves open" should only
   be emitted when the sources say each condition is partial.
8. **The direction of implication is not checked across strengths.** In S3 and S7 the chain used RH where its
   premise needed GRH or ERH. Composition needs a "stronger than" order: GRH ⇒ RH, never the reverse.
9. **Generic endpoints should be filtered before scoring.** Phrases like "proposition", "proof" or "numerical
   evidence" currently still score 0.87–0.95.

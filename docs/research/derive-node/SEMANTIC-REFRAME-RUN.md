# Semantic reframing: Collatz and Goldbach

The idea (from the project owner): don't attack an open problem head on, where mathematicians have been stuck.
Restate it through the relations between its terms (word, mathematical and logical), then reason over those
relations with deduction, abduction and induction. Derive and the Math node keep every step honest.

Full receipt: [semantic_reframe_run.json](semantic_reframe_run.json). Time: about 9 s on 4 CPU cores. No model
was used.

## How it works

**1. Relations are written at ingest** (`cpu_llm.term_relations`). Every ingested chunk is scanned, and each
relation becomes a row with the chunk id and sentence it came from. Document ingest writes the tenant's
`term_relations.json` next to `word_relations.json`. `tools/build_term_relations.py` builds the base table from
three sources:

| Source | Rows | Role |
|---|---|---|
| Derive knowledge base (OpenStax and curated entries) | 171 | 100 identities checked by the KB, definitions |
| Math relations primer (`src/cpu_llm/data/math_relations_primer.md`) | 222 | 33 stated relations between terms in standard results |
| WikiText-2 (Wikipedia paragraphs) | 168 | how people use math terms together |

There are three kinds of row:
- `word`: terms used in one sentence;
- `math`: equivalent, conjugate, implies, special case, inverse, predicts, is-a, equals;
- `logic`: written only by the inference rules.

A row says what a source states, not that it is true.

**2. Deduction** (`cpu_llm.semantic_reframe`). Twelve fixed rules close the stated relations: symmetry and
transitivity, implication through equivalence, contrapositive, and substitution of equivalent terms inside a
statement. The closure has 190 steps from 42 stated relations, and every step replays to its source chunks.

**3. Word layer.** Normalized PMI over the sentence co-occurrences measures how strongly people connect a
frame's terms with the problem's. A frame that is valid but weakly connected in text is the less-trodden kind.

**4. Checks.** The Math node compares each frame with the problem, integer by integer, on a range. Derive proves
the bridge identity where one exists.

**5. Abduction.** An observation computed by the Math node is matched to "X predicts Y" relations. X becomes a
hypothesis, and its numeric prediction is tested.

**6. Induction.** Law families are fitted to a computed series on its first 70% and judged on the held-out 30%.

## Goldbach

| Frame | How | Check on the range |
|---|---|---|
| every integer > 1 is the midpoint of two primes | stated | agrees for n ≤ 20,000; Derive: (n − d) + (n + d) = 2n |
| every integer > 1 is a symmetric prime pair around n | **deduced** (substitution) | agrees |
| the sumset P + P contains every even number > 2 | stated | agrees for 2n ≤ 40,000 |
| P + P contains every number whose last binary digit is 0 | **deduced** (substitution, twice) | agrees |
| weak Goldbach conjecture (necessary condition) | stated | holds on the range; Derive: 3 + (m − 3) = m |
| "weak Goldbach is false" (refutation route) | **deduced** (contrapositive) | no witness on the range |

**Abduction.** Observation: the number of Goldbach representations grows. That matched "the Hardy-Littlewood
estimate predicts …", so the estimate became the hypothesis. Tested at 40 points up to n = 100,000, the counts
average **0.969** of the predicted value (3% error).

**Induction, fed by the abduction.** Raw counts r(2n) swing with the prime factors of n, and no law fits them
(38% held-out error). The abduced hypothesis says the swing is its singular factor ∏(p − 1)/(p − 2). After
dividing by that factor, n/log²n predicts the held-out counts within **1.7%** and beats a power law (3.3%).

## Collatz

| Frame | How | Check on the range |
|---|---|---|
| every positive integer lies in the backward tree of 1 | stated | agrees for n ≤ 10,000 (values ≤ 2·10^6); Derive: 3((m − 1)/3) + 1 = m |
| no orbit diverges and the only cycle is trivial | stated | no other cycle for n ≤ 100,000 |
| no nontrivial cycle (necessary) | **deduced** (contrapositive) | agrees |
| no positive integer has an infinite stopping time | **deduced** | every n ≤ 100,000 drops below itself |
| no unbounded trajectory / no divergent orbit | **deduced** | not checkable on a finite range |
| the Collatz map on 2-adic integers is conjugate to the binary shift map | stated (Lagarias) | no computable form here |
| generalized Collatz problems are undecidable | stated (Conway) | — |

**Abduction.** Observation: trajectories decrease on average. The mean of log(next odd / n) over odd n up to
200,000 is −0.28764. That matched "a random walk with negative drift predicts …". The model predicts
log(3/4) = −0.28768, a **0.01%** error.

**Induction.** The number of classes mod 2^k that do not descend (k = 2…20) fits a geometric law best, but
with a 41% held-out error. The counts step irregularly, so no simple law was found.

## What this shows, and what it does not

- **It works as designed.** Relations come from ingested chunks with provenance. Deduction finds restatements
  that no single source states (the symmetric prime pair, the binary-digit forms, the contrapositives). The Math
  node and Derive check each frame. Abduction turned an observation into a tested hypothesis, and that hypothesis
  made induction work.
- **No open problem moved.** Every frame is equivalent to the problem, or weaker, so a frame is as hard as the
  original. The tested hypotheses (random walk, Hardy-Littlewood) are the standard heuristics. They explain the
  data but prove nothing.
- **The ideas come from the relations that were ingested.** The primer holds standard results. The less-trodden
  frames here are new combinations of them, not new mathematics. Ingesting more varied sources (other fields,
  older literature) is what would widen the search, and the rows record where each idea came from.
- **WikiText is thin on mathematics.** It has 20 uses of "prime" and none of "integer", so the word layer
  mostly reflects the knowledge base and the primer. A larger general corpus would measure human association
  better.
- **Phrase matching is literal.** "Sumset of the primes contains …" did not chain to "the sumset of the primes
  is a special case of an additive basis problem" because the phrases differ. A term-level match would find more.

## Round 2: more math sources (2026-12-03)

**Sources ingested.** None of these are committed. They are rebuilt locally (see Reproduce).

| Source | Licence | Size | Rows written |
|---|---|---|---|
| Wikipedia mathematics articles (Hugging Face `BitZone910/wiki_math`) | CC BY-SA 4.0 | 573,011 passages | 32,581 |
| ProofWiki theorems and the results each proof cites (`avewright/proofwiki-math`) | CC BY-SA 3.0 | 23,640 pages | 154,936 |
| arXiv abstracts on 30 topics (`tools/research/semantic/fetch_arxiv.py`, metadata only) | CC0 | 890 abstracts | 1,257 |

The corpus table has 188,774 rows: 180,316 math rows and 8,458 aggregate word rows.

- **Math rows by relation:** `uses` 110,700; `in_category` 43,762; `is_a` 20,151; `implies` 2,572;
  `equivalent` 2,209; `special_case_of` 479; `has_equivalent_definitions` 381; `predicts` 30; `inverse_of` 24;
  `conjugate` 8.
- **Provenance:** every math row keeps its chunk id (`wiki_math:<id>:<title>`, `proofwiki:<id>`, `arxiv:<id>`)
  and the sentence it came from.
- **Word rows:** these store cooccurrence counts per corpus, not per sentence.

Combined with the base table, the run reads 189,576 rows. It takes 65 s for both problems on a CPU, including
the checks.

**Noise found and fixed before this run.** The first pass over real text produced junk frames. Each cause was
fixed and has a regression test:

- **A whole clause read as a term.** "The present work focuses on the study of the renowned Collatz conjecture,
  also known as the 3x+1 problem" became an alias with a clause as its subject. Alias patterns now keep only
  the named term.
- **Substitution inside a longer name.** "Odd Goldbach conjecture" contains "Goldbach conjecture", and
  substituting there produced "odd every even number …". Substitution now replaces only a whole noun phrase,
  and the proof replay checks the same rule.
- **Vague subjects.** "An elementary conjecture implies the Goldbach conjecture" names nothing, so generic nouns
  without a proper name are dropped from implication and equivalence rows.
- **A false frame that passed its check.** Cutting phrases at "whose" turned "a number whose last binary digit
  is 0" into "a number". Substitution then gave "every number greater than 2 is a sum of two primes", which is
  false, and the Goldbach check passed it because it only looked for "sum of two primes". The cut was removed,
  and the Goldbach and sumset checks now apply only when the frame says "even", "divisible by 2" or "2n".
- **Missed links.** The focused neighbourhood now treats a statement and its negation as one node. It also
  reaches named terms inside a reached statement, and phrases that name the problem.

**What the new sources added.**

- **Collatz** (29 frames; 184 deduction steps, 40 of them stated):
  - Aliases from Wikipedia and arXiv: *3n+1 problem*, *3x+1 problem*, *Collatz problem*.
  - A necessary condition stated in Wikipedia: *the Collatz conjecture implies that (1 0) and (0 1) are the only
    parity cycles generated by positive whole numbers*. Its contrapositive is a refutation route: find a third
    parity cycle. The Math node has no check for this yet (`no_computable_form`).
  - Related maps from arXiv: *a notorious conjecture in arithmetic* (2010.12987) and *a theorem of the
    algorithmic theory of natural numbers* (2310.13035, a claim made in that abstract and not checked here). From
    Wikipedia: *undecidable problem*, then *decision problem*, then *yes-or-no question on an infinite set of
    inputs*. This undecidability route is where the reframe points away from number theory.
  - Strongest associated words: conjecture, trajectories, iterate, odd, stopping, sequence, undecidable, cycle,
    convergence.
- **Goldbach** (21 frames; 215 deduction steps, 41 of them stated):
  - From ProofWiki: *Goldbach conjecture implies Goldbach's marginal conjecture*, with its contrapositive, and the
    two ProofWiki results filed under the conjecture.
  - Restatements deduced by substitution: the symmetric prime pair, and the "divisible by 2" and "last binary
    digit 0" forms. All of these agree on the checked range.
  - Strongest associated words: Helfgott, prime, Littlewood, Euler, Hardy, odd, Fermat, Riemann.
- **Abduction and induction** did not change: Hardy–Littlewood 3.1% off at n ≤ 100,000; n/log²n has a 1.7%
  held-out error after the singular factor; Collatz drift is 0.01% off.

**Extraction errors still in the table.** These are stated rows, shown with their source, and not trusted:

- `is_a(strengthening of goldbach's conjecture, infinite number of twin primes)` misreads a Twin prime
  conjecture sentence.
- A Goldbach related map built from a clause in the Edward Waring article.

The pattern extractor reads sentences literally, so a reviewer should read the cited sentence before using any
stated row.

**Assessment.**

- More sources gave more ways to name and connect the problems: aliases, a parity-cycle condition, the
  undecidability route, ProofWiki neighbours.
- They did not give a proof. Every frame is still equivalent to the problem or weaker. Both problems remain
  `open_problem`, and nothing here is labelled verified beyond the finite checks shown.

## Round 3: the Riemann hypothesis (2026-12-03)

**What was added.**

- **A Riemann hypothesis section in the primer.** It states the standard equivalents with their citations:
  - zeros on the critical line;
  - Robin (1984), Lagarias (2002) and Schoenfeld (1976);
  - the Mertens function bound;
  - Li's criterion and the Nyman–Beurling criterion.

  It also states the implications (Lindelöf, the prime number theorem, GRH ⇒ weak Goldbach), the Hilbert–Pólya
  sufficient condition, two refutation routes, and the random-matrix (GUE) prediction.
- **Four finite checks:**
  - Robin's inequality, by divisor sums with numpy;
  - Lagarias's inequality;
  - Schoenfeld's bound, using π(x) by sieve and li(x) by Simpson's rule;
  - the zeros on the critical line. These are sign changes of Hardy's Z(t), computed with a vectorized
    Riemann–Siegel formula, and compared with mpmath's count N(T) of all zeros in the critical strip. mpmath is
    optional. Without it the check reports that the count is unavailable.
- **Abduction:** the nearest-neighbour spacing of zeros, unfolded to mean 1.
- **Induction:** the running maximum of |π(x) − li(x)|.

**Noise fixed for this problem.** Each fix has a test:

- **A shared name.** "Riemann" also names Riemann surfaces, integrals and mappings. When a name word appears in
  more than 40 phrases, only phrases containing the whole term ("generalized Riemann hypothesis") count as
  related.
- **Sentence fragments.** Wikipedia text with its formulas stripped left phrases such as "on average", "for all
  positive integers k and all positive real numbers ε" and "… the asymptotic notation meaning". Phrases that
  start with a preposition or end mid-clause are dropped.
- **The alias head cut.** "A partition of a positive integer n, also called an integer partition" had been
  cut to "positive integer n ≡ integer partition". That then substituted "integer partition" into Lagarias's
  criterion. The head is now cut only when the text is a clause.
- **Leftover row.** One row, "related is li's criterion", remains in the locally built table used for this run.
  The filter for it was added after the build.

**Result** (43 frames; 1,161 deduction steps, 67 of them stated; 189,424 rows; the three problems took 106 s
together).

| Frame | Kind | Check | Range and closest case |
|---|---|---|---|
| every nontrivial zero lies on the critical line | reformulation | agrees | all 649 zeros up to height 1000 are on the line (649 sign changes, N(1000) = 649) |
| σ(n) < e^γ n log log n for n > 5040 (Robin) | reformulation | agrees | 5041 ≤ n ≤ 10⁶; closest n = 10080, ratio 0.986 |
| σ(n) ≤ H_n + e^(H_n) log H_n (Lagarias) | reformulation | agrees | n ≤ 10⁶; closest n = 12, ratio 0.989 |
| \|π(x) − li(x)\| < √x log x / 8π for x ≥ 2657 (Schoenfeld) | reformulation | agrees | x ≤ 2·10⁶; closest x = 2658, ratio 0.980 |
| an n > 5040 failing Robin's inequality exists | refutation route | no witness | as above |
| a nontrivial zero off the critical line exists | refutation route | no witness | as above |
| Mertens growth, Keiper–Li positivity, Nyman–Beurling | reformulation | not checkable on a finite range | — |
| Hilbert–Pólya (zeros are eigenvalues of a self-adjoint operator) | sufficient condition | no computable form | — |
| generalized Riemann hypothesis | generalization | — | — |
| Lindelöf hypothesis, prime number theorem, zeros form a quasicrystal (Wikipedia) | necessary condition | — | — |

**Checking the checks.**

- Robin's inequality fails for exactly 26 numbers ≤ 5040, the largest being 5040. This is the known list, so
  finding it checks the divisor sums.
- The first zeros found are 14.137, 21.024 and 25.018, against the true values 14.1347, 21.0220 and 25.0109.
  The Riemann–Siegel approximation is weakest at small heights, so positions are good to about 0.01 there. The
  count is exact.

**Abduction.** The observation was the spacings between zeros. The table's relation "random matrix theory predicts
that the spacings follow the GUE distribution" (Montgomery 1973; Odlyzko 1987) gave the hypothesis. The test:

| Window | Zeros | Spacing variance | Share of gaps < 0.5 |
|---|---|---|---|
| 10 < t ≤ 3,000 | 2,469 | 0.149 | 0.081 |
| 10⁴ < t ≤ 1.3·10⁴ | 3,586 | 0.159 | 0.094 |
| 10⁵ < t ≤ 1.02·10⁵ | 3,083 | 0.164 | 0.096 |
| 10⁶ < t ≤ 1.001·10⁶ | 1,906 | 0.167 | 0.103 |
| GUE (Wigner surmise) | | 0.178 | 0.111 |
| independent points (Poisson) | | 1.000 | 0.393 |

- **The GUE prediction is 6% from the data at height 10⁶.** The gap closes as the height grows, which matches
  the known slow convergence of low zeros to GUE.
- **Poisson is off by a factor of six.** The zeros repel each other.

**Induction.** The running maximum of |π(x) − li(x)| was fitted at 40 points up to 10⁷:

| Law | Held-out error |
|---|---|
| x^0.37 | 11% |
| √x / log x | 14% |
| √x log x | 43% |

The data can't separate the first two this low. The error stays far below Schoenfeld's RH bound (347 against
about 2,000 at 10⁷). Induction is consistent with RH-sized errors, as expected, and proves nothing about larger x.

**Assessment.**

- **What the reframing did.** It turned "prove RH" into a set of arithmetic statements about divisor sums and
  prime counts. Each is equivalent to RH and checkable term by term. It also linked RH to a physical picture
  (eigenvalues, random matrices) that the zero data supports.
- **These are known reformulations.** Robin's and Lagarias's criteria are exactly the kind of semantic
  restatement the user asked for, but mathematicians found them, and they are as hard as RH.
- **No open problem moved.** The finite checks cover ranges far below what is already known. The zeros have been
  verified to height beyond 10¹², and Robin's inequality to very large n. The hypothesis remains `open_problem`,
  and nothing beyond the finite checks shown is labelled verified.

## Round 4: Erdős–Straus, Collatz and Goldbach again, one at a time (2026-12-03)

These are the three problems the earlier Math + Derive runs did not move. Each one got the Round 3
treatment: published equivalents with citations in the primer, a finite check for every computable frame,
a quantitative abduction test, and induction on a computed series. The run reads 189,000 rows.

### Erdős–Straus

The Math node's search is exhaustive: it tries every x, and the divisors of b² give every y and z.

| Frame | Kind | Check |
|---|---|---|
| 4/n is a sum of three unit fractions for every n > 1 | reformulation | agrees, every n ≤ 20,000 |
| … for every prime p | reformulation | agrees, all 9,592 primes ≤ 10⁵ |
| … for every prime p ≡ 1 (mod 24) | reformulation | agrees, all 9,732 such primes ≤ 10⁶ |
| … for every prime p that is a square mod 840 (Mordell 1969) | reformulation | agrees, all 4,519 such primes ≤ 2·10⁶ |
| a prime with no representation exists | refutation route | no witness ≤ 10⁵ |
| the Erdős–Sierpiński problem on m/n | generalization | — |

- **Mordell narrows the problem.** His identities cover every n outside six residue classes mod 840, which
  leaves the prime squares mod 840: one prime in eight.
- **The counter was checked.** The solution count f(n) is 1, 3, 3, 2, 8, 7, 10, 6, 12, 9, 21, 4, 17, 39 for
  n = 2…15, matching OEIS A192787 and a brute-force count for every n < 120.

**Abduction: the hypothesis did not survive the test on this range.**

- **The hypothesis.** The table's relation "the Elsholtz–Tao estimate predicts that the average number of
  solutions grows like the cube of log p" proposed it. The abstract of arXiv 1107.1010 confirms the theorem:
  N log²N ≪ Σ_{p≤N} f(p) ≪ N log²N log log N.
- **The measurement.** Average f(p) over 30 primes near p, at 12 points from p = 101 to 30,011, grows with
  exponent **2.03** in log p, against the predicted 3 (32% off).
- **The induction agrees.** a + b·log²p predicts the held-out points within 7%. a + b·log³p is 17% off, and a
  power law 28% off.
- **What it means.** The theorem is asymptotic and its constants are unknown, so the data is in a
  pre-asymptotic range. It does not contradict the theorem. The system reports the mismatch and keeps the
  hypothesis a hypothesis.

**Words most associated with the problem:** diophantine, fraction, Egyptian, unit. These only appeared after
accents and dashes were folded, since "Erdős–Straus", "Erdős-Straus" and "Erdos-Straus" were three different
names before.

### Collatz (32 frames)

- **New reformulation, checked:** the Syracuse map reaches 1 from every odd positive integer. It agrees on every
  n ≤ 10⁵.
- **New necessary condition, already a theorem:** almost all orbits attain almost bounded values (Tao 2019).
  Its contrapositive is a refutation route that is now closed, since the statement is proved.
- **Abduction, two tests of the random-walk model:**

  | Prediction | Predicted | Observed | Error |
  |---|---|---|---|
  | drift per odd step, log(3/4) | −0.28768 | −0.28764 | 0.01% |
  | total stopping time of n under T(n) = n/2 or (3n+1)/2: slope of 2/log(4/3) against ln n, windows [N, 2N) from 10³ to 10⁶ | 6.952 | 6.795 | 2.3% |

- **Induction:** the longest stopping time in [N, 2N) fits N^0.148 within 4% on held-out points, and
  a + b·log³N within 4.4%.
- **Words most associated with the problem:** Lagarias, Syracuse, trajectories, iterate, stopping, undecidable.

### Goldbach (22 frames)

- **New reformulation, checked:** every integer > 5 is a sum of three primes. This is Goldbach's own form, and
  it is equivalent because an even sum of three primes must contain 2. It agrees on every integer ≤ 2·10⁵.
- **New stated theorems:** Ramaré (every even number is a sum of at most six primes) and Montgomery–Vaughan
  (almost every even number is a sum of two primes).
- **The lower edge of the Goldbach comet:** the smallest r(2n) in each of 40 windows up to n = 500,000,
  computed for every n by one FFT convolution.
  - It rises from 25 near n = 1,000 to 3,888 near n = 490,000.
  - c·n/log²n predicts the held-out windows within **0.9%**. A power law is 31% off.
  - So even the worst case near 2n grows at the Hardy–Littlewood rate. This is the quantitative form of "a
    counterexample gets less likely as n grows", and it is evidence, not proof.
- **Abduction:** Hardy–Littlewood with the singular factor is 3.1% from the counts, unchanged.

### Riemann hypothesis

Unchanged from Round 3 (42 frames). The run now reports it alongside the others.

### Assessment

- **What the engine did, for all four problems:**
  - **Reformulation:** turned each problem into restatements that can be computed.
  - **Checks:** tested every computable restatement on a range.
  - **Abduction:** proposed explanatory models from the ingested relations and tested their numeric
    predictions against fresh computation.
  - **Induction:** fitted growth laws to computed series and judged them on held-out points.
- **Where it worked:**
  - **Collatz:** the random-walk model's predictions held to 0.01% and 2.3%.
  - **Goldbach:** Hardy–Littlewood fits the comet's lower edge within 0.9%.
  - **Riemann hypothesis:** GUE is 6% from the zero spacings.
  - **Erdős–Straus:** the published asymptotic's exponent was not seen on the computable range, and the
    receipt says so.
- **No problem moved.** Every reformulation is equivalent to the original or weaker. Every check is finite, and
  every model is a heuristic or an asymptotic theorem about averages. All four remain `open_problem`.
- **The search space is the ingested relations.** The engine combines what was ingested and tests it. A
  restatement nobody has written down can only appear by deduction across sources. In this run, those
  deductions (the binary-digit and symmetric-pair forms, the contrapositives) are new combinations, not new
  mathematics.

## Round 5: a wider knowledge base, and proposals across fields (2026-12-03)

### Option 1: sources outside mathematics

| Source | Licence | Size | Relations written |
|---|---|---|---|
| English Wikipedia, shard 0 of 41 (`wikimedia/wikipedia` 20231101.en): every field | CC BY-SA 4.0 | 156,289 articles, 1,030,165 paragraphs | 2,368 typed, plus word cooccurrence |
| arXiv abstracts outside mathematics: physics, nonlinear dynamics, theoretical CS, information theory, quantitative biology | CC0 | 22,694 abstracts on 60 cross-field topics | 868 typed (740 `is_a`, 63 `implies`, 34 `equivalent`, 24 `predicts`), plus word cooccurrence |

- **Where the abstracts came from.** The arXiv API rate-limited every request (HTTP 429) for over ten minutes.
  The fetcher now honours Retry-After and backs off, but at that rate the fetch would have taken hours. So the
  abstracts were selected instead from the bulk CC0 metadata (`gfissore/arxiv-abstracts-2021`, 2 million
  abstracts) by `tools/research/semantic/select_arxiv_cross.py`, which sends no request to arXiv.
- **A science vocabulary was needed.** The extractor previously kept only relations between mathematical terms.
  A vocabulary of physics, computation, biology and information terms (`SCIENCE_TERMS`: spectrum, chaos,
  lattice, entropy, automata, halting, genome, …) now lets outside-field relations in, such as "halting problem
  is_a undecidable problem" and "random matrix theory predicts energy levels of heavy nuclei follow the GUE
  distribution".
- **Totals.** The tables now hold 227,325 rows.
- **The yield from general text is low.** About 2,400 typed relations came from a million Wikipedia
  paragraphs. The sentence patterns are strict, so most general prose states no relation they can read.

### Option 2: proposals (`cpu_llm.semantic_proposals`)

A proposal is a relation that no source states.

**How proposals are made:**

- **Analogy.** A phrase around the problem (a frame, an abduced prediction, or a short phrase in its deduction
  neighbourhood) is compared with the subjects of all other rows. Only shared words that are rare (in at most
  300 phrases) and are not names (Riemann, Goldbach, Hilbert …) count as structure. The score is symmetric
  in the rarity of both phrases, and rows from the outside fields get a 25% bonus. What the other row states
  about its subject is proposed for the problem's phrase.
- **Association gap.** An outside-field word that co-occurs strongly with the problem (NPMI) but has no stated
  path to it.

**What is guaranteed for every proposal:**

- its status is `proposed`;
- it cites the rows on both sides and the sentence it came from;
- it goes through the same checks as a frame;
- it is never written to the table (a test checks this).

The derive-assist summary sends up to three proposals to the model, marked `proposed`.

**What came out.** For each problem, the cross-field links worth a person's attention, with every one still
unverified:

| Problem | Proposed link | Field | Why it is not nonsense |
|---|---|---|---|
| Riemann | Riemann zeta ↔ Ihara zeta function of a finite graph | Wikipedia mathematics | a known analogy: a graph's Ihara zeta satisfies its own "Riemann hypothesis" exactly when the graph is Ramanujan |
| Riemann | zeros are eigenvalues of a self-adjoint operator ↔ Minakshisundaram–Pleijel zeta, which encodes the eigenvalues of a Laplacian | Wikipedia | the spectral (Hilbert–Pólya) route, through a zeta function built from a real spectrum |
| Riemann | Weil's positivity criterion ↔ "statistical-mechanical n-point functions satisfy positivity" | Wikipedia mathematics | reflection positivity in physics, set beside RH's positivity criteria |
| Riemann | association gap: eigenstate, eigenstate thermalization hypothesis | arXiv physics | quantum chaos, the same family as the GUE result |
| Collatz | stopping time ↔ "the martingale strategy fails even with unbounded stopping time" | Wikipedia mathematics | stopping times of random walks, the probabilistic side of the random-walk model that predicted Collatz data within 0.01% |
| Collatz | dense orbits ↔ cell dynamical system model, iterated function systems | arXiv physics, Wikipedia | dynamical-systems settings for the 2-adic shift-map picture |
| Collatz | a question on an infinite set of inputs ↔ a regular language accepted by an automaton | Wikipedia mathematics | the automaton route (Conway's undecidable generalization; 2-adic automata) |
| Goldbach | the zeros form a quasicrystal ↔ Minakshisundaram–Pleijel zeta | Wikipedia | reached through Goldbach's neighbourhood: the explicit formula ties prime pairs to zeta zeros |
| Erdős–Straus | the Mordell frame ↔ arithmetic modulo a prime forms a field | Wikipedia mathematics | weak: a generic fact |

**The rest is still noise.** Most proposals share topic words without shared structure. For example:

- "square triangular number" ↔ "phase shift of 0°";
- "the Syracuse map reaches 1" ↔ "the sum of the first odd integers is a perfect square";
- "results about the distribution of primes" ↔ Kőnig's theorem.

None of the proposals has a computable form the Math node can check (`no_computable_form`), so none is even
evidence yet.

### Assessment

- **The knowledge base is wider.** Physics, computation and biology text is in the table, with provenance, and
  the proposal step does reach it. The Ihara, spectral and positivity links for RH, and the stopping-time and
  automaton links for Collatz, are the kind of cross-field connection the method was meant to find.
- **The links are already known.** Each one is something specialists know (Ihara 1966, Hilbert–Pólya,
  Conway 1972). The engine found them without being told, which shows the mechanism works. It did not find a
  connection nobody has made.
- **Matching is lexical.** A proposal needs shared rare words, so a structural analogy phrased in different words
  is missed. Better matching would need embeddings or a model as a contributor. Either could only rank
  proposals: they would stay proposals until a source or a check supports them.
- **No problem moved.** All four remain `open_problem`.

## Round 6: testing the strongest proposals (2026-12-03)

`cpu_llm.analogy_tests` gives four of the Round 5 proposals a computable form. `semantic_proposals.attach_tests`
runs each test once and attaches the result to every proposal that matches it. A test checks a consequence of
a proposal on a finite range. A supported proposal stays `proposed`, and its problem stays open.

| Proposal | What was computed | Result |
|---|---|---|
| Riemann zeta ↔ Ihara zeta of a finite graph | Ihara's determinant formula gives each pole from an adjacency eigenvalue λ (1 − λu + qu² = 0). The graph analogue of RH says every nontrivial pole has \|u\| = q^(−1/2). It was compared with the Ramanujan condition \|λ\| ≤ 2√q on 64 graphs: Petersen, K6, K12, a 3-regular bottleneck graph, 30 random 3-regular graphs on 200 vertices and 30 random 5-regular graphs on 100 vertices (built by degree-preserving edge swaps) | **supported.** 54 graphs are Ramanujan and satisfy graph-RH; 10 are neither (the bottleneck graph has λ₂ = 2.921 > 2√2 and one pole off the line); 0 disagree |
| Zeros are the eigenvalues of a self-adjoint operator (Hilbert–Pólya) | Spacing variance of the zeros at height 10⁶ (0.167), against 20 simulated 400×400 real-symmetric (GOE) and complex-Hermitian (GUE) operators, bulk-unfolded | **supported.** GUE 0.173 ± 0.017, GOE 0.285 ± 0.026: the zeros match GUE |
| Collatz stopping time ↔ martingale stopping times | First passage of a random walk with step mean μ = ½·log(3/4) and variance σ² from log n to 0 predicts Var(steps) ≈ (σ²/\|μ\|³)·ln n = 101.4·ln n. Measured over [N, 2N) for N from 10³ to 2·10⁶ | **supported asymptotically.** The slope over the upper half of the windows is 97.0 (4.3% low). The slope over all windows is 88.3 (13% low), and local slopes rise from about 70 at N ≈ 10³ to 96–100 at N ≥ 10⁵. Judging on the upper half was decided after seeing this trend, and the full-range number is reported alongside |
| Collatz ↔ automata and regular languages | A 3-state carry transducer reads n's binary digits, least significant first, and outputs T(n) = n/2 or (3n+1)/2 without arithmetic on n | **supported.** Equal to the arithmetic for every n ≤ 10⁵ (it is exact by construction: the test checks the code) |

**What this adds.**

- **One consequence derived from data.** The symmetry-class test turns the Hilbert–Pólya proposal into a
  constraint: an operator whose eigenvalues are the zeta zeros would have GUE spacings. So it would be complex
  Hermitian, not real symmetric, which means it could not be time-reversal invariant. This is Berry's known
  conclusion, reached here from a proposal the engine made and a computation it ran.
- **The Ihara test confirms a theorem.** It confirms the transferred statement in both directions (Ramanujan
  ⇔ graph RH), and it confirms the code. It says nothing new about the Riemann zeta: the graph case is
  provable because a graph has a finite adjacency operator, and that is exactly the operator the Riemann case
  lacks.
- **The martingale link fits Collatz data in its second moment, not just its first.**
  - mean: 6.82 against 6.95;
  - variance: 97 against 101 at large N.

  The random walk describes the statistics of stopping times. As before, statistics are not a proof, and
  the model is silent about the exceptional n a proof must exclude.
- **The transducer makes the automaton link exact for one step.** The conjecture is about iterating the step,
  and Conway showed that the iteration of generalized maps of this kind can be undecidable.

**Not tested.** The Goldbach and Erdős–Straus proposals have no computable form, and the remaining proposals
are lexical noise.

**Assessment.** The proposals that survived testing are the ones that point at known theory: the graph RH, the
GUE symmetry class, first-passage statistics, and the finite-state Collatz step. The pipeline now runs from
"words that co-occur across fields" to "a computed consequence of the proposed link". None of the four
problems moved.

## Reproduce

```bash
python tools/build_term_relations.py                                  # the base table (about 5 s)
python tools/research/semantic/run.py run.json                        # this run (about 9 s)
# Round 2: download the three sources above, then
python tools/research/semantic/fetch_arxiv.py arxiv_abstracts.json    # about 2 min (3 s between requests)
python tools/build_math_corpus_relations.py term_relations_math.json \
    --wiki wiki_math.jsonl --proofwiki proofwiki.parquet --arxiv arxiv_abstracts.json   # about 40 min, all cores
python tools/research/semantic/run.py run.json term_relations_math.json   # four problems, about 6 min
python tools/research/semantic/run.py run.json term_relations_math.json --only=erdos_straus   # one problem
# Round 5: Wikipedia shard 0 and the bulk arXiv metadata (no API requests), then
python -I tools/research/semantic/select_arxiv_cross.py arxiv-abstracts.jsonl.gz arxiv_cross_field.json   # 8 min
python tools/build_math_corpus_relations.py term_relations_wide.json --wiki wiki_math.jsonl \
    --proofwiki proofwiki.parquet --arxiv arxiv_abstracts.json --wikipedia en-00000.parquet
python tools/build_math_corpus_relations.py term_relations_cross.json --arxiv-cross arxiv_cross_field.json
python tools/research/semantic/run.py run.json term_relations_wide.json term_relations_cross.json   # about 6 min
pytest tests/test_semantic_reframe.py
```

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

## Reproduce

```bash
python tools/build_term_relations.py                                  # the base table (about 5 s)
python tools/research/semantic/run.py run.json                        # this run (about 9 s)
pytest tests/test_semantic_reframe.py
```

# Frontier and Discovery Synthesis on the open-problems chunks

Date: 2026-12-04. Branch `claude/cpullm-master-implementation-xlk0se` (not merged to main).

## What was run

- **Corpus.** `scripts/build_corpus.py` selected 2,826 passages from 2,799 sources that bear on the Collatz,
  Goldbach and Erdős–Straus conjectures, the Riemann hypothesis, and the cross-field links the semantic proposals
  found (Ihara zeta, random matrices/GUE, stopping times and martingales, automata).
  - By source: wiki_math 1,871, arXiv 608, cross-field arXiv 302, ProofWiki 10, Wikipedia 7, primer 1.
  - Two Wikipedia pages are still noise.
- **Ingest.** The passages went into a new tenant, `open-problems-2`, with `consolidate="end"`.
  - Time: 4,130 s, all spent in the CPU sentence encoder. Peak RSS was 3.9 GB.
  - The first attempt never finished. `merge_chunks` re-read and rewrote the whole relation table once per
    document, so ingest time grew quadratically with the number of documents. Fixed in `6c3fafb` with a regression test.
- **Nodes.** `scripts/run.py` sent `orchestration={"mode": "research", "deepen_top": 2, "synthesis": "auto"}`.
  - Frontier, 8 topics: the orchestrator ran Frontier, then Deepen on the top two, then the Discovery Synthesis
    node on the Frontier seeds.
  - "Synthesize:", 6 cross-field pairs: the Discovery Synthesis node directly.
- **Outputs.** Receipts are in `out/receipts/`, the per-run log is `out/runs.json`, and `scripts/summarize.py`
  produced `out/summary.json`.

## Guarantees held

- Every output is `UNVERIFIED_HYPOTHESIS`.
- `hypotheses_promoted = 0` and no index writes, in all 14 runs.
- Every lead cites the chunks it was built from and states a disproof test.
- No external model was called.

## What came back

The "on-topic" column counts returned leads whose text names the topic's own words, for example "collatz" for
Collatz. It measures topic drift, not quality.

| Run | Frontier (returned / generated, on-topic) | Synthesis leads, on-topic of top 10 |
|---|---|---|
| Frontier: Collatz conjecture | 36 / 165, **0/36** | 30, **0/10** |
| Frontier: Goldbach conjecture | 36 / 130, 13/36 | 30, 4/10 |
| Frontier: Erdős–Straus conjecture | 35 / 158, **0/35** | 30, **0/10** |
| Frontier: Riemann hypothesis | 34 / 191, 32/34 | 30, 9/10 |
| Frontier: zeros of the Riemann zeta function | 50 / 369, 34/50 | 30, 7/10 |
| Frontier: Ihara zeta function | 29 / 236, 2/29 | 30, 0/10 |
| Frontier: random matrix theory | 35 / 194, 5/35 | 30, 4/10 |
| Frontier: stopping time of the Collatz map | 6 / 55 (shortage), 0/6 | none; bridge ran, judged "adequate" |
| Synthesize: zeta zeros + random matrix theory | — | 30, 6/10 |
| Synthesize: Ihara zeta + Riemann hypothesis | — | 30, 7/10 |
| Synthesize: Collatz stopping time + random walk | — | 30, 8/10 |
| Synthesize: Collatz map + finite automata | — | 15, 3/10 |
| Synthesize: Erdős–Straus + Egyptian fractions | — | 30, 0/10 |
| Synthesize: Goldbach + circle method | — | 30, 4/10 |

### Representative leads (all unverified)

**Riemann hypothesis.** This was the best-focused run.

- "quite sharp bounds and strong bounds may stand or fall together because both rest on Riemann hypothesis"
- "a suitable analog of the Selberg trace formula may support the weak Goldbach conjecture through the
  (generalized) Riemann hypothesis"

Both restate known conditional structure: results of the form "under GRH …", and Selberg trace formula analogues.
They are correct-shaped but not new.

**Zeta zeros + random matrix theory.** The top recombination lead:

- "percolation transition may decrease local quantum field theory through distribution of largest eigenvalue
  λ_max, loop-erased random walk, …"

It chains statistical-physics abstracts and does not touch the zeta–GUE link, which the semantic-reframe round
had already tested (GUE spacing variance 0.173 vs GOE 0.285).

**Collatz map + finite automata.**

- "state of cell may constrain Collatz sequences through rule"

This is the only Collatz-specific structural lead. It points at the automaton or transducer view, which
`analogy_tests.collatz_transducer` already makes exact for n ≤ 1e5.

**Collatz stopping time + random walk.** The leads are about loop-erased random walks and freezing transitions, not
about the Collatz stopping time. The relevant prediction (random-walk stopping slope 6.95 vs the observed 6.80) is
already in the semantic-reframe receipts.

## Defects found (not fixed in this round)

1. **Generic focus words cause topic drift.** For "Collatz conjecture" the focus terms were `collatz` and
   `conjecture`. Every Collatz passage loses to the many passages stating "X implies Y conjecture", so all 36
   Frontier leads were about Cramér, Legendre, Andrica, twin-prime and Goldbach. Erdős–Straus drifted the same way.
   - Fix to consider: when a topic has a distinctive name word, drop the generic words (conjecture, hypothesis,
     theory, function, map, time) from the focus terms, or require the name word.
2. **The name "Erdős" was cut to the focus term `erdo`.** The topic tokenizer strips the accented letter instead of
   folding it, so "Erdős–Straus" never matches the corpus spelling "Erdos–Straus". `term_relations.fold`
   already handles this and could be reused.
3. **Synthesis seeds ignore the topic when Frontier drifts.** Collatz, Goldbach, Erdős–Straus, "Erdős–Straus +
   Egyptian fractions" and "Goldbach + circle method" produced the same top three leads (GRH → Andrica via the
   Parity conjecture; Hasse → Legendre/Andrica via the Weil conjectures). Synthesis evolves whatever the
   seeds are and has no check of its own that the seeds match the requested topic.
4. **The bridge judges adequacy without checking the topic.** "Stopping time of the Collatz map" ended in a
   shortage: 6 leads against a target of 10, none on topic. As designed, the orchestrator scheduled the bridge
   (`discovery_repair`). The bridge answered "adequate on the original query; stop reason adequate_candidates" and
   tried no repaired query, although none of its leads names Collatz or stopping. Its adequacy test counts
   candidates, not whether they are on topic.

## Verdict

- **Pipeline.** The nodes ran end to end at research scale and every safety property held: nothing was promoted
  or written to the index, every lead cites its premises, and every lead states a disproof test.
- **Open problems.** None of the four moved. No lead is a candidate result.
- **On-topic leads.** The Riemann hypothesis leads restate known conditional structure. The automata lead points
  at a view that was already tested.
- **Collatz and Erdős–Straus.** Their runs are dominated by topic drift: defects 1–4 above.
- **Value of the run.** It found defects that make Frontier and Synthesis weaker on name-led topics. Fixing 1–4
  should come before running these nodes on open problems again.

## After the fixes (baseline before the dictionary/mask change)

The same 14 runs were repeated on the same loaded tenant (`out-v2/`) after commit `9c268cd` and its follow-up. The
follow-up fixed further leaks the first rerun showed:

- A bare generic join term ("estimates", "rule", "error") no longer joins two papers.
- Sentence fragments are no longer accepted as terms.
- A mixed logical and causal pair is read as two routes, not a compounding mechanism.
- Bridge repairs keep the objective: no kind-word-only queries, no noise words, and no off-objective candidates.

| | First run (`out/`) | After fixes (`out-v2/`) |
|---|---|---|
| Distinct leads | 172 (496 outputs) | 3 (4 outputs) |
| Survive the rule checks | 14 | 1 |
| Valid on reading | 1 (Erdős Problem 690 dependency) | 1 (GRH / "quantum deformation" are separate routes to weak Goldbach; valid in form, no value: weak Goldbach is proved and the second source is fringe) |
| Runs that abstain (insufficient evidence) | 0 | 12 of 14 |

The nodes now abstain instead of drifting. That is the correct behaviour on this corpus, but it also shows how
little the relation extraction gets out of 2,826 passages: Collatz yields 24 candidates, all rejected.

**Next.** The owner is adding a dictionary and mask system to the engine, so that multi-word expressions ("opt
out", and similarly "zero-free region", "stopping time", "Egyptian fraction") keep their connections. Once it lands,
these steps follow:

1. Re-ingest the corpus. Relations are extracted at ingest, so the loaded tenant must be rebuilt (about 70 minutes).
2. Rerun the 14 runs into `out-v3/`.
3. Collect and verify the leads with the same scripts.
4. Compare `out/`, `out-v2/` and `out-v3/` side by side.

## Combined run: reframing outputs as Frontier topics and Synthesis seeds (`out-combined/`)

The first two runs used bare problem names. This run started both nodes from the semantic reframing receipts
(`../derive-node/semantic-reframe-corpus-run.json`). The script is `scripts/combined.py`. It used the same
tenant (`open-problems-2`, 2,825 passages) and the engine as it was before the dictionary/mask change.

- **Frontier in research mode** ran on 25 topics. Each topic was a computationally checked reframe of a problem,
  or a cross-field analogue it had been tested against. Example: "no nontrivial cycle", rather than "Collatz conjecture".
  - By problem: 1 Erdős–Straus, 9 Collatz, 7 Goldbach, 8 Riemann.
- **Seeded Discovery Synthesis**, one run per problem. The seeds were the reframing frames and the analogy proposals.
  Each premise cites the relation-table row and the source sentence it came from.
  - Frames of kind `related_map` were not used as seeds. Those frames name a related object, not a logical
    consequence, so reading them as "supports" would assert something the source does not say.
  - Sufficient conditions are seeded as frame ⇒ problem. My first pass seeded them the other way round, which was
    my error. Only the seeded runs were repeated after the fix.

### Outcome

| | Result |
|---|---|
| Frontier topics | 25: 14 insufficient evidence, 11 shortage (Goldbach 6, Collatz 2, Riemann 2, Erdős–Straus 1) |
| Seeded Synthesis | 111 seeds in, 59 returned. Of those, 56 are the seeds themselves, which are known reframings and not new. 3 are new: Goldbach competing explanation 1, Riemann recombination 2 |
| Distinct leads after collection | 67, of which 8 come from neither a seed nor a reframing |
| Those 8, after the rule checks | 4 survive |
| Valid on reading | 2, both trivial; **none has value** |

The four survivors, read against their sources:

1. **GRH and "inverse quantum deformation of a closed curve" are separate routes to weak Goldbach.** This lead also
   appeared in `out-v2`. Its form is valid, but it has no value: weak Goldbach is proved (Helfgott 2013), and the
   second source is fringe.
2. **Hilbert–Pólya ⇒ RH ⇒ prime number theorem.** Valid, but trivial. Anything that implies RH implies every
   consequence of RH, and the PNT has been proved since 1896.
3. **Hilbert–Pólya ⇒ RH ⇒ "most profound secret of prime numbers".** Trivial, and the endpoint says nothing.
   The generic-term filter missed it.
4. **"Inverse quantum deformation … may explain changes in Goldbach conjecture that are attributed to [a
   reformulation of it]".** Malformed. The competing-explanation operator applied a causal template to two
   logically equivalent statements.

### Defects this run exposed

10. **Sentence-length topics lose their focus.** A topic such as "every even number greater than 2 is a sum of two
    primes" scopes on ordinary words (even, number, sum, prime). Frontier then returns "strong bias" leads that join
    a paper on signature bits to a paper on regression residuals.
    - Fix to consider: run Frontier on the frame's term, not its sentence. Or let the query lexicon mark the
      frame's head phrase as the focus.
11. **LaTeX list markers pass as terms.** "iii)~We" became a term. The fragment filter should reject terms that
    start with a list marker or contain `~`.
12. **Synthesis recombination can pass through its own conclusion.** A first-pass lead read "divergent orbit may
    decrease collatz conjecture through collatz conjecture, generalized collatz problem". A chain's `via` must
    not contain its object.
13. **The competing-explanation and recombination operators use causal verbs on logical premises.** They write
    "may increase", "may decrease" and "explain changes in" where the premises are implications. The verb should
    follow the premise kind ("may imply", "would refute"), as Frontier now does.
14. **"Most profound secret of prime numbers" is not flagged as an empty term.** The modifier list should cover
    evaluative words such as profound, deep, important and famous.
15. **Seeded Synthesis mostly returns its input.** 56 of 59 returned hypotheses are the seeds. With seeds that
    already passed the reframing checks, the operators find few joins in this corpus. That is consistent with the
    thin relation extraction that the dictionary/mask change is meant to fix.

### What this means

Using the reframing outputs did not change the answer. On this corpus and this engine, no lead advances any of the
four problems. The run did confirm three things:

- The reframing techniques are now wired into both nodes. Reruns are a single command.
- The guarantees still hold: no promotion, no index writes, and every lead cites its premises and their source rows.
- Where the nodes say anything new, it is either a known consequence or a defect from the list above.

Rerun after the dictionary/mask change:

```
python scripts/combined.py ../derive-node/semantic-reframe-corpus-run.json out-combined-v2 <tenant> TABLE.json...
```

## Advisory fuzzy-logic / generic-conceptual recovery (`out-fuzzy/`)

A separate recovery pass, run on the 25 Frontier topics that returned insufficient evidence or a shortage
in the combined run. The discovery path builds Frontier's graph with no encoder, so it connects only terms
that share a head noun. This pass adds the two techniques by name:

- **generic conceptual** — match the topic to graph terms by sentence-encoder cosine, not shared words, so a
  conceptually near term enters the neighbourhood with no word in common.
- **fuzzy logic** — each match is a degree of membership (a linear ramp from a cosine floor θ to 1.0), and a
  lead's confidence is the fuzzy-AND (product t-norm) of the membership and the edge weight.

Module: `src/cpu_llm/fuzzy_recovery.py`. Harness: `scripts/fuzzy_run.py`. It never touches the deterministic
Frontier result, writes nothing to the index, and labels every lead `UNVERIFIED_HYPOTHESIS` with promotion
blocked and source spans. CPU-only callers (no encoder) get `status=skipped`.

### An encoder bug found and fixed first

The pipeline's 1024-d tensor is not a plain embedding: dimensions `[0:16]` are a header control manifest
(`PSMTensorContract.HEADER`), one slot of which holds ~1.8e26. Taking cosine over the full tensor makes every
pair look identical (cosine 1.0). The first run "recovered" all 25 topics for that reason and was discarded.
The semantic vector is the dense core `[16:384]` (`PSMTensorContract.DENSE_CORE`); the retrieval engine already
slices it, and the harness now does too. On the dense core the cosines are sensible: "no nontrivial cycle" ~
"periodic orbit" = 0.71, "Riemann hypothesis" ~ "zeros of the zeta function" = 0.75, unrelated pairs ~0.44–0.59.
Because the unrelated baseline is ~0.5, θ is set to 0.62.

### Outcome

| | Result |
|---|---|
| Topics (insufficient or shortage) | 25 |
| Recovered an advisory lead | **3** |
| Still empty | 22 |
| Index writes / promotions | 0 / 0 |

The three, read against their sources:

1. **Collatz, "every positive integer has a finite stopping time"** → nearest concept "concept of stopped
   martingale" (cos 0.74). The conceptual bridge is **right** — stopping time ↔ stopped martingale is the
   martingale analogy the semantic-reframe round already explored — but the edge that term carries is generic
   ("...causes series of important theorems"), so the lead has no value.
2. **Goldbach, "every even number greater than 2 is a sum of two primes"** → nearest concepts "Goldbach weak
   conjecture" (0.76) and "Goldbach conjecture" (0.73). Generic-conceptual matching **correctly** recognised the
   restatement that exact scoping missed (no shared stemmed word). The downstream edge is the known GRH ⇒ weak
   Goldbach structure and the fringe "inverse quantum deformation" edge — nothing new.
3. **Goldbach, "sumset of the primes contains every even number..."** → same Goldbach concepts; same known/fringe
   edges.

### What the experiment shows

- The technique **does** what it should: it reaches the conceptually correct neighbours that exact head-noun
  scoping drops (stopping-time ~ martingale, the two Goldbach restatements). That is a real, visible effect.
- It produces **no new valuable lead**. In every recovered case the conceptual bridge is sound but the relation
  edge the neighbour carries is generic or already known. The bottleneck is relation-extraction quality, not
  conceptual reach — the same conclusion as the earlier rounds, and the reason for the dictionary/mask work.
- Memberships are modest (0.30–0.36) because real matches top out at ~0.74–0.76 against a ~0.5 baseline; the
  ranking is sound but the absolute confidence is low, as an advisory signal should be.
- A side finding reinforcing the above: the dependency parser extracts causal edges ("X causes Y") but not plain
  implication ("X implies Y") in short forms, which is part of why the math-implication chains are so thin.

Rerun after the dictionary/mask re-ingest (relations are richer then):

```
python scripts/fuzzy_run.py out-combined/runs.json out-fuzzy-v2 <tenant> [--theta=0.62]
```

## Multi-node reasoning recovery (`out-reasoning/`)

The fuzzy pass was the first reasoning node; the recovery now runs the **node ensemble**. When Frontier
returns `insufficient_evidence` (it found nothing on the topic) or an invention request yields no seed, the
appliance runs `app.reasoning_recovery(topic)`, which takes the fuzzy conceptual reach and scores each lead with
four nodes: **fuzzy** (membership in the topic's conceptual neighbourhood), **inductive** (Laplace support from
the count of distinct sources carrying the relation), **evidential** (Dempster-Shafer combination of those two
masses into one belief), and **abductive** (endpoints several leads converge on, ranked as competing
explanations). It stays advisory — no index write, `UNVERIFIED_HYPOTHESIS`, `promotion="blocked"` — and skips
cleanly with no encoder, so CPU-only callers are unaffected.

It is wired at the two triggers the request named: the discovery **bridge** engine attaches it when its
deterministic repair still ends `insufficient_evidence`, and the **invention** producer attaches it when the
Invention core returns no proposal.

### Outcome (`open-problems-2`, 2825 chunks, 25 insufficient/shortage topics, θ=0.62)

| Topic | Leads | Top lead anchor → relation → endpoint | sources | belief |
|---|---|---|---|---|
| Goldbach (sum of two primes) | 1 | Goldbach weak conjecture → supports → generalized Riemann hypothesis | 2 | 0.75 |
| Goldbach (sumset of primes) | 2 | Goldbach weak conjecture → supports → generalized Riemann hypothesis | 2 | 0.73 |
| Collatz (finite stopping time) | 1 | stopped martingale → causes → series of important theorems | 1 | 0.66 |

### What the ensemble adds, and what it does not

- **Reach is unchanged: 3/25**, the same three the fuzzy pass recovered. The ensemble does not widen conceptual
  reach — that is still bottlenecked by relation-extraction quality, not by the number of reasoning modes.
- What it adds is **calibrated confidence**: the belief rises with the count of independent sources carrying the
  relation (both Goldbach leads, at 2 sources, score ~0.74; the single-source Collatz lead scores 0.66) while the
  low fuzzy membership (0.32–0.36) keeps the absolute belief modest, as an advisory signal should be. Endpoints
  that several leads share are surfaced as `convergent_endpoints` via the abductive node.
- The conclusion from the fuzzy round stands: the bridge is sound, the carried relation is generic or already
  known. Re-measure after the dictionary/mask re-ingest:

```
python scripts/reasoning_run.py out-combined/runs.json out-reasoning-v2 <tenant> [--theta=0.62]
```

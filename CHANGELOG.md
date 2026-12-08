# Changelog

Release notes for each version are in [docs/releases](docs/releases). This file summarizes what each release added,
so the README can describe the current version only.

## 1.17.0

- Reviewed policy recovery preserves cited partial answers and asks for one case fact
  when it can change an incomplete decision. Structured confirmations can resume evaluation.
- Frontier and Discovery Synthesis return advisory Conceptual Frontier results from scoped evidence.
  Frontier includes the 18-node reasoning panel on its top hypothesis.
- The policy case study records all 24 frozen questions, model evaluations, and follow-up traces.
  [Release notes](docs/releases/1.17.0.md)

### Research and orchestration changes

Specified in [docs/frontier-deepen-v2-spec.md](docs/frontier-deepen-v2-spec.md), from the quantum computing audit.

- **Derive in the Meta-Orchestrator, with an optional LLM proposer.** A new `derive` intent covers "Show …", "Prove
  …" about integers or primes, named conjectures, and `derive: <statement>`.
  - `symbolic.derive` (CPU) and `symbolic.llm_derive` are registered capabilities.
  - In `symbolic.llm_derive`, an external model with the new `math_reformulator` role proposes lemmas in the
    Derive grammar, and `derive()` checks each one (`cpu_llm.derive_assist`). Only derived statements are claimed,
    as themselves, and known open problems stay `open_problem`.
  - The next round receives the failures and Derive's reasons.
  - Strict mode and deny-by-default disclosure make no call.
  - Claim-ledger value-conflict heuristics now skip formal statements, which read "divisible by 3" and "divisible
    by 4" as conflicting.
- **Math + Derive + LLM in one loop (`cpu_llm.math_probe`, `derive_assist` v2).**
  - The model may now also propose bounded computations (`probe`): Collatz, Goldbach, Erdős–Straus solutions,
    primes between squares, and the primes left outside listed residue classes or Erdős–Straus forms. Probes are
    allow-listed and clamped (no caller code); results go back to the model as observations and are published
    only as `computed_verified` for their range, never as proof.
  - Every grammar statement is first screened by the Math node at small positive integers; a statement that
    fails is refuted with the point and never reaches Derive (`caught_by_math_node`).
  - Up to three rounds; `proposal_seconds` lets a research run give Derive more time per proposal.
  - `collatz_descent` probe: the residue classes mod 2**k whose shared parity steps bring n below itself (counts
    match OEIS A076227). Collatz run: Derive derived the step chains for 4k + 1, 16k + 3 and 32k + 11; the
    conjecture stays open. Fixed: the integer screen read "is odd" as "is divisible by 2".
- **Semantic reframing (`cpu_llm.term_relations`, `cpu_llm.semantic_reframe`).**
  - Ingest writes typed term relations (word cooccurrence; math: equivalent, conjugate, implies, special case,
    inverse, predicts, is-a, KB identities) into `term_relations.json` in the tenant cache, one row per source
    chunk. `tools/build_term_relations.py` builds the base table from the Derive KB, a math relations primer and
    WikiText-2.
  - Deduction by twelve fixed rules (including contrapositive and substitution of equivalents) with replayable
    proofs; frames of a problem (reformulations, necessary and sufficient conditions, refutation routes,
    generalizations); NPMI association from the word layer; Math-node checks per frame and Derive bridge
    identities; abduction from observations to tested hypotheses; induction with held-out error.
  - Derive assist sends open problems' frames (public base table only) to the model.
  - More math sources: `tools/build_math_corpus_relations.py` ingests Wikipedia mathematics (CC BY-SA 4.0),
    ProofWiki (CC BY-SA 3.0) and arXiv abstracts (`tools/research/semantic/fetch_arxiv.py`, CC0) into a local
    corpus table with per-chunk provenance. New ProofWiki rows: `uses`, `in_category`,
    `has_equivalent_definitions`. New sentence patterns: also known as, reformulated as, generalizes, follows
    from, is stronger than. `combined_table`; a focused neighbourhood for deduction; `related_results`;
    `strongest` words. `tools/research/semantic/run.py` takes corpus tables.
  - Fixed before the corpus run:
    - substitution only replaces a whole noun phrase, never part of a longer name;
    - alias clauses keep only the named term;
    - generic subjects ("an elementary conjecture") are dropped;
    - an unbalanced parenthesis is cut off a phrase;
    - the Goldbach and sumset checks apply only to frames that say "even", "divisible by 2" or "2n". Before
      this, a frame that had lost "even" passed its check.
  - Riemann hypothesis:
    - a primer section of its standard equivalents and implications;
    - finite checks of Robin's, Lagarias's and Schoenfeld's criteria;
    - zeros on the critical line, from a numpy Riemann–Siegel Z(t) against mpmath's N(T) (optional);
    - GUE spacing abduction, and new induction laws `sqrt_log` and `sqrt_over_log`.
  - Fixed for it:
    - a name word shared by many concepts ("Riemann") no longer makes related maps;
    - phrases left as fragments when formulas were stripped are dropped;
    - the alias head is cut only for clauses;
    - `problem_term` strips "prove" and similar verbs.
  - Erdős–Straus, Collatz and Goldbach, second pass:
    - equivalents and checks: Erdős–Straus for all primes, p ≡ 1 (mod 24) and Mordell's squares mod 840;
      Syracuse; ternary Goldbach;
    - `es_solution_count` (OEIS A192787) and `es_counts` for the Elsholtz–Tao exponent;
      `collatz_stopping_slope`; `goldbach_lower_edge` by FFT;
    - laws `log2` and `log3`;
    - `run.py` runs problems one at a time (`--only=`).
  - Fixed:
    - accents and dashes fold in keys and word terms;
    - subjects that are clauses ("… concerns the representation …") are rejected;
    - abduction keeps one prediction per hypothesis.
  - Wider knowledge base and proposals:
    - `SCIENCE_TERMS` (physics, computation, biology, information) let outside-field relations in;
    - `--wikipedia` (wikimedia/wikipedia parquet) and `--arxiv-cross` inputs to the corpus builder;
    - `fetch_arxiv.py --cross-field` (60 topics) backs off on HTTP 429;
    - `select_arxiv_cross.py` selects cross-field abstracts from the bulk CC0 metadata without API requests;
    - `cpu_llm.semantic_proposals`: analogy (rare shared words, names excluded, symmetric score, outside fields
      preferred) and association-gap proposals with status `proposed`, cited and checked, never written to the
      table; `reframe(..., proposals=True)`; up to three proposals in the derive-assist summary.
  - `cpu_llm.analogy_tests`: computable tests for proposals, attached by `semantic_proposals.attach_tests`:
    - `ihara_graph_rh`, with a random regular generator using edge swaps;
    - `symmetry_class` (GOE vs GUE);
    - `collatz_first_passage` (stopping-time variance);
    - `collatz_transducer`.
- **Bug fixes.** A Derive-only request no longer also calls the generic hybrid producer
  (`hybrid.status = "handled_by_node"`); "Explain 3*4 = 12" and other operator-only Explain requests route to
  Derive.
- **Derive knowledge-base audit (`audit_kb`) and a correctness fix.**
  - Every entry is re-checked instead of trusting its stored check. No stored value was wrong, but
    (a**m)**n = a**(m*n) and (a*b)**m = a**m*b**m were stored without their conditions (a, b > 0). Derive
    published "Show sqrt(a**2) = a" as `derived_approximate`.
  - These rules now carry their conditions and are not used for rewriting.
  - The step checker and counterexample search sample negative values, so both statements are refuted.
  - 30 table-caption concept names are now terms, 79 formula-only entries are labelled, and one duplicate is
    marked.
  - New curated entries: unit fraction, Egyptian fraction, quadratic residue, the multiples lemma, and Mordell's
    obstruction (cited, not re-proved). New Derive form: "Show r is (not) a quadratic residue mod m".
  - Frozen M4 benchmark, rerun in this container:
    - "Show 7**n - 1 is divisible by 6" (frozen as `not_derivable` before the factoring rule) now derives by
      factoring with the assumption n >= 1. The frozen label scores it `wrong_published`; the label was not
      edited after seeing results.
    - The sec/csc identity times out at seconds=10 here before and after this change (31 states, 11-13 s); it
      took 8.8 s on the machine that froze the benchmark.
- **Erdős–Straus, round 2.** 57 more families for moduli 4q, 8q and 24q (q <= 97), all derived by Derive, cover
  18,057 of the 20,513 hard-class primes below 10^7. Mordell's obstruction means no finite list covers them all.
  The proposer shape found families almost only for q = 3 (mod 4).
- **Erdős–Straus run.**
  - Derive derived 8 residue-class identity families, proposed by Claude acting as the model. They leave exactly
    Mordell's six classes mod 840 open.
  - A false proposal was refuted, and the conjecture stays `open_problem`.
  - New pieces: the open-problem entry `erdos_straus`, a regression test, the scripts in
    `tools/research/erdos_straus/`, and the report `docs/research/derive-node/ERDOS-STRAUS-RUN.md`.
  - "Unit fractions" and "Egyptian fractions" now route proof requests to Derive.
- **Long-standing test failures fixed.**
  - A document request with a research plan read the source snapshot twice: once for the document and once for
    the attached Nammade diagnostic scan. With no `as_of` given, the two reads could see different data. The scan
    now reuses the document's snapshot (filtered to the caller's scope, and within the scan's own size limits).
  - The fresh request-pipeline corpus test expected contract `v2-fresh`; the generator has produced `v3-fresh`
    since it was added. The test now expects `v3-fresh`.
- **Derive knowledge base and coverage.**
  - Curated (labelled, never quoted) definitions: even integer, odd integer, the division algorithm, mathematical
    induction, and the difference-of-powers factoring.
  - Divisibility now tries three methods in order:
    - a direct factor;
    - the factoring rule for a^n − b^n (with the assumption n ≥ 1 stated), new family `factoring`;
    - residues over all variables (up to 64 cases; modulus up to 30, was 12).
  - "Show 7**n - 1 is divisible by 6" was `incomplete` and is now derived by factoring. The residue-only family
    still leaves it incomplete.

- **Two-anchor families folded.** With n causes and m remedies of X, Frontier produced n(n-1)/2 entries "A and B
  may jointly drive X" and n x m entries "the increase in X from A may be offset by B" (28, then 35, of 50 entries
  on the forgetting corpus). Each relation and hub now keeps its best two two-anchor entries; the others are listed
  under the first one's `similar_pairs`, and `folded_pairs` counts them. Nothing is dropped from the receipt.
- **Dependency parser path checked on full text.** With spaCy `en_core_web_lg` (the optional `prompt_nlp` extra),
  the share of extracted relations with a weak term fell from 43% to 37.5% (forgetting) and 35% to 32%
  (hallucination) on the cleaned full-text corpora, at the same Frontier time. Hyphenated words stay whole
  ("high-quality", not "high - quality"), and title-case headings ("Probing and Mitigating Hallucinations in
  Speech") are not terms. `en_core_web_sm` misparses phrases such as "memory bandwidth"; prefer the large model.
- **Named methods anchor.** "Replay method" and "adapter-based tuning methods" name a mechanism and are now usable
  terms; "better methods", "proposed method" and a bare "method" are still rejected. "8B" in a model name is no
  longer read as a footnote marker.
- **Ingest about 2x faster on a large knowledge base.** Chunks are encoded in length order (a batch is padded to
  its longest text; the same 32-chunk batch took 3.7 s or 10.3 s depending on the mix), and the word adjacency
  used to sign each chunk is built once per document instead of once per chunk. On the 5,684-chunk hallucination
  corpus a 36k-character paper went from 22-29 s to 13-14 s. Stored rows, order and vectors are unchanged.
- **More Frontier fragments rejected** (hallucination corpus): verb-led terms ("cause hallucinations"), bare
  "majority", and terms whose head is only a generic noun ("model from an arbitrary finetuning dataset").
- **Knowledge-base validation** (`cpu_llm.kb_validation`, `Appliance.validate_kb`, `ingest(validate=...)`). The engines
  depend on the stored text, so the knowledge base can now be graded: text-extraction damage, bibliography, table
  and duplicate noise, topic coverage, and how many usable relations each document gives the engines, with a
  per-document verdict and advice. Read-only; `validate="repair"` joins only extraction breaks the ingested text
  attests. Frontier marks hypotheses whose cited chunks are damaged (`source_warnings`, `source_quality`).
  `ingest` results are unchanged unless `validate` is set.
- **Frontier errors from the full-text run fixed:** a spacing diaeresis and dotless i ("na¨ıve") keep the word;
  clauses and titles ("Replay method can reduce forgetting", "Conditional Finetuning Reduces Forgetting"),
  purpose phrases ("method to help classifiers"), preposition-led and trailing-participle fragments, and acronyms
  glued to words cannot anchor; "balance between X" has head "balance"; "less forgetting" and "little forgetting"
  no longer bridge to "catastrophic forgetting" (this was a sign error); the screened list is spread across hubs
  like the unscreened one, so one hub's pairs ("A and B may jointly drive X") cannot fill it; "Gains in X" became
  "The increase in X" for the offset reading.
- **Speed: ingestion and Frontier on large full-text corpora.** Profiled on 73 full-text arXiv papers (6,033 chunks).
  Ingestion no longer builds and discards an in-memory PrismRAG word taxonomy per document (`bind_word_taxonomy`
  stored the binding but threw the Louvain result away, ~30% of ingest time), and `KnowledgeGraph.replace` keeps a
  bounded cache of fact-endpoint vectors so terms repeated across documents are encoded once. Frontier keeps unit
  term vectors per encoder (weakly keyed, bounded) so repeated Frontier/Deepen calls do not re-encode terms, and the
  leading-hypothesis check now looks up similarity lazily instead of re-encoding every term in the graph. On the
  forgetting corpus: ~160 s with 0 of 15 leading checks completed (deadline) -> 64 s cold with 15 of 15, 22 s warm.
  Vectors, results and the public API are unchanged.
- **Hypothesis wording from a live test on two open AI problems** (catastrophic forgetting, LLM hallucination):
  - Two interventions that each *reduce* the same outcome are no longer called bottlenecks ("jointly constrain").
    They become a low-ranked `jointly_reduce` reading: "A and B may both reduce C, and their gains may overlap
    rather than add up", with a sub-additivity test. The bottleneck reading needs a source that says "limits".
  - Subjects stop at reporting verbs ("Experiments show X reduces Y" gives X) and drop helper verbs ("X helps to
    reduce Y"). Objects stop at wh-clauses.
  - Anaphoric terms ("such hallucinations"), evaluative problem words ("serious problems", "major challenge") and
    bare generic nouns ("models", "approach") cannot anchor a hypothesis. Discovery Synthesis now applies the same
    term check (`weak_term_reason`) in its gate.
  - Full-text papers: a term that acts on a quantity ("reducing forgetting", "a model to counteract forgetting") no
    longer bridges to that quantity, which had flipped chain signs. Generic heads ("learning", "performance") need
    a shared modifier to bridge. PDF ligatures and accents are normalised ("ﬁne-tuning", "naïve"), leading section
    labels ("Abstract") are dropped, and an object stops at a capitalised verb where PDF lines ran together.
- **Artefact filter.** Section headers, figure labels, author names, words merged by text extraction, meta nouns
  and bare comparator quantities no longer become hypothesis terms or candidate controls (`pre_thinker:artefact`).
- **Composition gate.**
  - Every Deepen receipt and Frontier check carries `lead_status`.
  - Contradictions that rest only on differently worded terms become `bridge_mismatch` instead of `contested`.
  - Contested and meaning-mismatched leads get a `resolve_first` plan instead of an experiment.
- **Coverage gaps.** Weak or missing links report document coverage. Thin coverage gives `coverage_gap` and an
  `add_sources` action.
- **Variable types.** Terms are typed as intervention, observable property, noise channel or outcome metric.
  Fixed properties and noise sources route to stratified or observational designs instead of a 2×2 factorial.
- **Suggested procedures.** Plans list cited setups that measure each variable, labelled not validated.
- **Frontier options.**
  - `screen` drops generic entries, re-ranks by relevance and novelty, and checks a shortlist with the novelty
    review.
  - `axiom_sources` marks background sources.
  - `topic_match` reports topic drift.
  - With checks requested, generation reserves 20% of the time budget for them.
- **Free-form Deepen.** Plain forms such as "A may reduce C", "A limits C via B" and "C may grow exponentially
  with A" are read, with a one-link `direct` pattern.
- **Prior art (opt-in).** `cpu_llm.literature_arxiv.ArxivReviewer` searches arXiv. The novelty review reports
  `prior_art_status`, which is never a finding.
- **Scale warnings.** Adjacent links at time scales 1,000× apart, or two abstraction levels apart, are flagged
  for review.
- **Derive node (experimental, Python API).** `cpu_llm.derive_node.derive(problem)` derives statements step by
  step from cited definitions (OpenStax first editions, CC BY 4.0), with reframing (exponential form, residues,
  pairing, telescoping, geometric series, repeated addition, distributivity), a check on every step, and
  refutation by counterexample.
  - Frozen pilot: 49 cases, 0 wrong derivations, 33 derived, 5 refuted.
  - Not yet routed from `ask`.
- **Math node.** `Math: <problem>`, natural forms ("Solve ...", "Integrate ...", "Is N prime?", "cube root of N")
  or `compute=`.
  - Covers equations and systems, inequalities, derivatives, integrals, limits, sums, algebra, k-th roots of numbers
    with up to 100,000 digits, primality, factorization, gcd, factorials, modular inverses and matrices.
  - Answers are published only after an independent check (`computed` or `computed_approximate`). Failed checks
    are never published.
- **Arithmetic fixes.**
  - Exact rational arithmetic: big products and powers were rounded after 50 digits.
  - Exact square roots: a 57-digit perfect square returned the wrong last digit.
  - Non-terminating results are marked as rounded.
  - Equations are refused instead of answered with a fragment ("Solve x^2 - 5x + 6 = 0" returned "2-5 = -3").
- **Usability.**
  - Frontier, Deepen, invention and CrossDomain return `answer_status: "unavailable"` with an `error` record (and log a
    warning) when the database cannot be read, instead of an empty `partial` result.
  - `Appliance(state_dir=...)` and `CPU_LLM_STATE_DIR` fix where local state lives; the working-directory default is
    logged.
  - New `cpu-llm-doctor` (setup checks with fixes) and `cpu-llm-ask` (ask from the command line).
  - `cpu_llm.results`: `require_complete`, `hypotheses`, `shortlist`, `lead_status`, `citations`.
  - A worker pool that fails because the `__main__` guard is missing now says so.
- **Ingestion speed.**
  - Relation edges stay in memory between ingests: about 14% faster per document on a 3,369-chunk knowledge base.
  - `ingest(..., consolidate="end")` consolidates once per call: about 3.4× faster for folders. It is opt-in.

## 1.16.0

- **Deepen research review.** Annotates each hypothesis without changing Frontier's candidates, ranking or limits:
  - semantic bridge warnings when linked terms change modifiers or meaning ("low weight decay" vs "increasing
    weight decay");
  - a `composition` assessment separate from per-link support, plus an interaction status;
  - operational test plans with user-supplied definitions, levels, units and protocol, `readiness`, and a list of
    `research_actions`;
  - candidate-control roles (outcome predictor, shared cause, downstream), never adjusted automatically;
  - cited source conditions and context;
  - progressive "Go deeper" follow-ups;
  - an optional novelty review that reports overlap in the knowledge base (`deepen={"hypothesis": ..., "novelty": True}`),
    with an operator-registered literature reviewer that is off by default.
- Deepen accepts an envelope: `deepen={"hypothesis", "definitions", "protocol", "novelty", "external_review"}`.
- Frontier/Deepen correctness fixes (direction across every link, negation semantics, shared request budget).
- Install the newest source with `pip install "git+https://github.com/insightitsGit/cpullm@main"`.

## 1.15.0

- **Frontier node.** `Frontier: <topic>.`, `frontier=True`, or `"frontier"` on `/v1/ask`.
  - Returns 10 to 50 ranked, cited `UNVERIFIED_HYPOTHESIS` entries built from relation combinations across one
    authorized snapshot.
  - Each candidate passes abductive, deductive and pre-thinker filters.
  - Each entry carries source-support, relevance and novelty scores, and a falsification test.
  - Budgets cover rounds, candidates, edges, memory and time.
  - Relevance is scaled by term specificity, and no single term may fill the top of the list.
- **Deepen node.** `Deepen: <hypothesis>.`, `deepen=<hypothesis>`, or `"deepen"` on `/v1/ask`. Checks one hypothesis
  link by link and returns supporting and contrary evidence, predictions, existing setups, confounders and a test
  plan.
- **Frontier checks its leading entries with Deepen** (five by default; `deepen_top` sets 0–10), and contested
  entries are flagged.
- **Natural-language routing.**
  - "What unexplored connections exist around X?" and "What don't we know about X?" go to Frontier.
  - "Check this hypothesis: …" goes to Deepen.
  - "Deepen idea N" works as a session follow-up.
  - These forms apply only when no existing specialist claims the prompt.
- **Dependency-parsed relations** when the `prompt_nlp` extra and a spaCy English model are installed, with an
  encoder cosine check on head-noun bridges.
- **Grounded inference expansion** (after 1.14.0):
  - deduction shared across research, Nammade and CrossDomain;
  - temporal, inductive and abductive analyses over selected JSON records;
  - clarified source-only APIs and evidence contracts.
- **Documentation.** The README is restructured for users and agents; `AGENTS.md` and
  `docs/agent-tool-schema.json` are added.

## 1.14.0

- Research routes as a literature-synthesis layer:
  - Innovation, hypothesis generation and the Nammade comparison run in parallel on one snapshot;
  - each reading is listed as its own option;
  - the reply explains why an option abstains or states an unverified hypothesis.
- Abductive bridge for disjoint stored bounds on one observable that differ on a named regime variable.
- Nammade scans (`Nammade: <topic>`, `nammade=True`).
- Evidence panel and executable research workspace (`Appliance.run_research_test`).
- Opt-in PrismLexicon vocabulary adaptation (`prismlexicon=True`, `target_level`).
- Grounded deductive inference with replayable proofs (`Infer whether …`, `inference={...}`).

## 1.13.1

- Request handling:
  - shared questions are split into cited lookups;
  - presentation instructions are separated from fact lookup;
  - evidence is searched before clarifying explicit factual requests.
- Direct measurements, color checks, exact location quotes and possession joins keep their source evidence.
- Conservative, corpus-backed spelling repair.
- Optional external LLM fallback, off by default, labelled `external_unverified`.
- Service operations: credential reload at authentication time, optional mutation audit (`--audit-db`).
- The revised synthetic request benchmark passed 460/460 rows at `7adf319`. See the
  [benchmark validity review](docs/benchmark-validity-review.md#recorded-results).

## 1.13.0

- Chunk inventory (`How many chunks …`, `app.chunk_inventory`, `/v1/chunks`).
- Confirmed single-chunk deletion (`app.delete_chunk`, `/v1/delete-chunk`) and team `admin` / `reader` roles.
- Parallel ingestion encoding (`encoder_workers`, 1–4).

## 1.12.x

- Research planning for document requests, with long-response targets.
- Bounded relationship-loop search (`Show relationship loops for X`, `cycle_search`).
- Taxonomy-driven invention with session follow-ups (`Invention: X`, `invent=True`).
- CrossDomain joins across knowledge-base prefixes, and Constraint Check for intervals.
- Numerical constraint scans (`scan_leptogenesis`, `evaluate_invention_constraints`).

## 1.11.2

- Learned writer fallback requires `CPU_LLM_ALLOW_LEARNED_WRITER=1`.
- HTTP bodies are capped at 1 MiB with a 10-second socket inactivity timeout.
- Child-safety compatibility warnings.
- Exact bare-number equivalence in strict conflict checks.
- Source run: 925 passed, 56 skipped, 3 expected failures. See the
  [1.11.2 build validation](docs/releases/1.11.2-build-validation.md).

## 1.11.1 and earlier

See [docs/releases](docs/releases) and the [release provenance](docs/release-publishing.md).

# Derive node: solving by definition and change of perspective

Status: milestones 1–4 are implemented and merged into `main` (2026-12-01). Milestone 4's frozen pilot published 0 wrong derivations (`docs/research/derive-node/M4-REPORT.md`). Milestone 5, wiring `Derive:` into `ask`, is next; until then the node is a Python API (`cpu_llm.derive_node.derive`).

## 1. Idea

The Math node computes answers and checks them. It does not use the evidence engine, and it does not explain *why*
an answer holds. The Derive node asks a different question: **can a problem be solved by going back to what its
symbols mean, and by looking at it through another definition?**

Two observations motivate it:

1. **Operations are definitions.** 3 × 2 means "two copies of 3 added": 3 + 3. sin and cos are coordinates on the
   unit circle, so sin²x + cos²x = 1 is Pythagoras. A derivative is a limit of difference quotients. A solver that
   knows these meanings, and the relations between them, can connect a problem to facts it does not mention.
2. **Many problems are solved by redefining them.** Pólya's heuristics (*How to Solve It*, 1945) include restating
   the problem and going back to definitions. Newell and Simon (*Human Problem Solving*, 1972) described problem
   solving as search in a problem space that depends on the representation. Kaplan and Simon ("In search of
   insight", *Cognitive Psychology* 22, 1990) showed that insight in the mutilated-checkerboard problem comes from
   switching to a representation, colour parity, in which the answer is immediate.

The node turns these observations into a bounded, checkable procedure. In order:
- represent each mathematical concept by its definitions and its relations to other concepts, as cited chunks;
- rewrite a problem into those definitions, or into an alternative representation;
- search for a chain of steps that reaches the goal;
- check every step;
- return the derivation with a citation for each step.

## 2. Principles carried over from CPU-LLM

| CPU-LLM principle | In the Derive node |
|---|---|
| Answers come from sources, with citations | Every step applies a definition or relation stored as a chunk, and cites it |
| No generated factual wording | Steps are rule applications rendered from templates; no learned text generation |
| Deterministic, replayable | The same knowledge base, problem and budgets give the same derivation |
| Abstain rather than guess | A step that fails its check is discarded. With no complete chain, the result is `incomplete` with the best partial path, never an answer |
| Unverified ideas are labelled | A promising reframing that is not completed is reported as an `UNVERIFIED_HYPOTHESIS` lead, as in Frontier |
| Budgets and receipts | Bounded search (states, depth, time). The receipt holds the path, the rules used and the checks |
| CPU-first | Retrieval uses the existing encoder; rewriting and checks use SymPy and exact arithmetic |

## 3. The definition knowledge base

Each concept is a chunk with three parts:
- **words**, so the encoder can find it;
- **formal rules**, so it can be applied;
- **links**, so concepts keep their relations.

```yaml
concept: sine
description: >-
  The sine of an angle x is the y-coordinate of the point reached by turning x radians around the unit circle
  from (1, 0).
rules:
  - id: trig.pythagorean
    name: Pythagorean identity
    lhs: sin(x)^2 + cos(x)^2
    rhs: 1
    conditions: []
    direction: both
  - id: trig.euler.sin
    name: Euler form of sine
    lhs: sin(x)
    rhs: (exp(I*x) - exp(-I*x)) / (2*I)
    representation: exponential
links: [cosine (same point, x-coordinate), exponential (Euler's formula), unit circle, Pythagoras]
source: <textbook, section and licence, or the user's document id>
```

- **Definitions** have the role `definition` (for example multiplication as repeated addition, or a derivative as
  a limit). **Relations** have the role `relation` (for example the Pythagorean identity, or the derivative of sine).
  **Representations** have the role `representation`: alternative views of the same object, such as exponential
  form, the unit circle, modular residues, a factored polynomial, parity or a generating function.
- **Conditions** are explicit (x ≠ 0, n a natural number, a > 0). A rule applies only when its conditions are shown
  to hold, or are carried as assumptions in the receipt.
- **Sources.** Rules are extracted from openly licensed textbooks (for example OpenStax, CC BY 4.0) or the user's
  own documents. A rule written by the maintainers is labelled `curated`, never presented as a textbook quote.
- **Base definitions are used for meaning, not for computing.** 3 × 2 may be unfolded to 3 + 3 to explain or to
  connect. A product of two 20-digit numbers is not unfolded; it is computed with certified arithmetic, the Math
  node's existing path.

## 4. Pipeline

| Stage | What it does | Reuses |
|---|---|---|
| `derive_parse` | Parse the problem and its goal: solve, simplify, show, evaluate or count | Math node's safe parser |
| `derive_unfold` | For each operator and function, retrieve its definition chunks by symbol and by encoder similarity of their descriptions. This builds a concept graph of the problem: which concepts occur and how they link | Retrieval, encoder |
| `derive_reframe` | Generate alternative representations of the problem from `representation` rules, for example sin and cos to exponential form, an integer to its residue mod n, a polynomial to its factored form, a sum to paired terms. Each reframing is a candidate problem in a new space | New; Frontier-style candidate generation |
| `derive_connect` | Bounded best-first search over rewrite steps in each representation. States are expressions; moves apply a retrieved rule; the score favours smaller expressions and closeness to the goal form. Budgets cover states, depth, rules and time | Frontier budgets and streaming |
| `derive_check` | Check each step: the rule instance must hold exactly (symbolic difference 0 under its conditions), or else at random rational points with high precision (labelled numeric), and its conditions must be met. The final result is also checked by the Math node | Deepen's link checks; Math node certificates |
| `derive_answer` | Return the derivation: each step's before and after, the rule, its citation and its check; the representation used; and the status | Receipts |

**Statuses:**
- `derived`: a complete chain, every step checked exactly;
- `derived_approximate`: some step was only checked numerically;
- `incomplete`: no complete chain within budget. The best partial path is returned, plus any reframings that looked
  promising, as unverified leads;
- `unsupported`: open problems, proofs beyond identity checking, or concepts with no definitions in the knowledge
  base;
- `needs_clarification`: the problem cannot be read.

Strict mode allows only `derived`.

**Relation to Frontier and Deepen.** `derive_reframe` plays Frontier's role: it proposes connections, here between
representations, that the problem does not state. `derive_check` plays Deepen's role: it examines each link. The
difference is that every link here is a formal rule, so it can be checked exactly rather than with evidence quotes.

## 5. First domains for the pilot

The chosen domains are ones where a change of definition is the known key to the solution, where steps can be
checked exactly, and where open textbooks provide the definitions.

| Domain | The reframing that solves it | Example problems |
|---|---|---|
| **Trigonometry** | unit circle / Pythagoras; exponential (Euler) form; angle-sum rules | simplify (1 − cos²x)/sin x; prove sin 2x = 2 sin x cos x; solve 2sin²x + 3cos x − 3 = 0 |
| **Sums and series** | pairing (Gauss), telescoping by partial fractions, sums as differences | 1 + 2 + … + n; Σ 1/(k(k+1)); Σ (2k − 1) = n² |
| **Divisibility and parity** | even = 2k and odd = 2k + 1; arithmetic of residues mod n | n² − n is always even; n³ − n is divisible by 6; last digit of 7^2026 |
| **Arithmetic meaning** (explanatory) | multiplication as repeated addition, powers as repeated multiplication, distributivity | explain 3 × 2 = 6; show (a + b)² = a² + 2ab + b² from distributivity |

In the divisibility and sums domains, "proofs" are statements true for every n. The node shows them by symbolic
reasoning over the representation, for example expanding with n = 2k + 1 and checking both parity cases. It does not
claim a general proof system: such a result is labelled with the cases and representation it covers.

## 6. Evaluation plan

- **Knowledge base.** About 100 rules across the four domains, each with a description, formal rule, conditions,
  links and source. Rules from open textbooks are cited by section; maintainer-written ones are labelled `curated`.
- **Problem set.** About 40 problems, 10 per domain, frozen with expected results before any run, plus negative
  controls:
  - a false identity, which must not be "proved";
  - a problem needing a missing definition, which must be `incomplete` or `unsupported`, not guessed;
  - a malformed input.
- **Metrics:**
  - complete cited derivations;
  - **wrong steps published (must be 0)**;
  - false statements "derived" (must be 0);
  - incomplete-but-solvable;
  - which reframings were used;
  - steps and time per problem.
- **Baselines.** The Math node on the same problems answers without a derivation. A search without the reframing
  stage measures what the change of perspective adds.
- **Ablations.** Remove one representation family at a time (exponential form, residues, pairing) to see which
  problems depend on it.

## 7. Risks and limits

- **Search explosion.** Rewrite spaces grow fast. Budgets, a goal-directed score and representation-specific rule
  subsets keep it bounded; failures are reported as `incomplete`.
- **Choosing the right relation.** This is the premise-selection problem of automated theorem proving, an open
  research area. Retrieval by description similarity is a heuristic and will miss some relations; the ablation
  measures how much.
- **Rule correctness.** A wrong rule in the knowledge base would produce wrong steps. Every rule instance is
  checked, and every rule is tested when it is added (exact identity check, or random-point check with its
  conditions).
- **Scope.** This is not a theorem prover. Identities, equations and properties over finite case splits are in
  scope. Statements needing induction beyond a known closed form, or open problems, are not.
- **Cost of unfolding.** Base definitions can make expressions explode, as with repeated addition. Unfolding is
  limited to explanation steps and small cases.

## 8. Milestones

1. **Knowledge-base format and loader**, ingested as chunks, with rule tests. Seed with trigonometry and sums.
   **Done:**
   - **Source.** `src/cpu_llm/data/derive_kb_openstax_1e.json` holds 155 entries from OpenStax first editions
     (CC BY 4.0). The second editions are CC BY-NC-SA and are not used.
   - **Contents:**
     - 70 identities, each checked true (most exactly);
     - book derivations kept as numbered steps;
     - 21 definition formulas;
     - 32 glossary definitions and one prose definition ("Multiplication is a way to represent repeated
       addition.");
     - 31 numeric instances.
   - **Build.** It is reproducible with `tools/build_derive_kb.py` against pinned commits. Attribution is in
     `THIRD_PARTY_NOTICES.md`, and tests are in `tests/test_derive_kb.py`.
   - **Ingestion.** Once ingested, definition questions ("What is the sine function?", "What is multiplication?")
     are answered from these sources. Glossary entries are framed as "The X is …" sentences; the definition text
     is verbatim.
2. **Unfold and connect** in one representation, with step checks and receipts.
   **Done:**
   - **Implementation.** `src/cpu_llm/derive_node.py` has:
     - rules from the knowledge base in both directions and rearranged;
     - premise selection by function symbol plus one hop;
     - best-first search over rule applications to subexpressions, sub-sums and sub-products, plus algebra steps
       labelled as algebra;
     - an exact or 25-digit check of every step, and a final check;
     - the statuses `derived`, `derived_approximate`, `incomplete`, `refuted` (with a counterexample) and
       `needs_clarification`.
   - **Frozen benchmark** (`docs/research/derive-node/benchmark_m2.py`):
     - 22 of 22 true trigonometric simplifications and identities derived, every step checked and cited;
     - **0 wrong derivations**;
     - 4 of 4 false statements refuted;
     - with algebra moves only (no textbook rules), 0 of 22: the definitions and relations make the connection.
   - **Tests** are in `tests/test_derive_node.py`.
3. **Reframing:** exponential form, residues mod n, pairing and telescoping.
   **Done:**
   - **`derive_reframe`** lists the representation a problem can move to. `derive` searches the written form
     first and, when that is incomplete, searches each reframing. The receipt names the one that made the
     derivation possible. `reframe=False` keeps the milestone-2 search.
   - **Exponential form.** Sine and cosine as `exp(I*x)` are not in the extracted first-edition modules
     (`m51289`, `m51290`, and the other modules in the knowledge base). They are curated representations,
     checked exactly, and never cited as textbook quotations.
   - **Residues.** "For all n" is a case split `n = m*k + r`. Each residue is checked by polynomial division,
     and the result is labelled as covering exactly those residues. The words "divisible" and "multiple" are
     the Prealgebra definitions in `m53009`. A false claim is refuted with an integer counterexample.
     *Extended on 2026-12-01:* moduli up to 100, up to 3 integer variables, and at most 1,000 residue cases per
     argument, within the time budget. See `docs/research/derive-node/open-problems.md`.
   - **Primes and finite checks** (2026-12-01, `src/cpu_llm/derive_check.py`):
     - `Show <E> is prime` is refuted by a value that is not prime, and is otherwise `incomplete`;
     - `Check <claim> for <n> from <a> to <b>` checks every integer in the range;
     - the named checks are `Goldbach`, `Collatz` and `Robin`;
     - statuses are `checked` and `checked_approximate`, with coverage that says it is not a proof for every n.
   - **Sums.** Subscripted definition formulas are loaded (`S_n`, the geometric formula) but are not used as
     ordinary rewrite rules. An arithmetic series is paired and then cites the series formula; a geometric
     series cites its formula and records `r != 1`; a partial-fraction telescope is checked term by term.
   - **Arithmetic meaning.** "Multiplication is a way to represent repeated addition" (`m52998`) is an
     explanation step. A product is unfolded only for 2 to 12 copies. `(a + b)**2` is expanded from the
     distributive property (`m53099`), with like terms collected as algebra.
4. **Frozen pilot benchmark**, baselines and ablations, then a report.
   **Done** (`80af26f` freezes the cases, `f29e358` is the recorded run, report in
   `docs/research/derive-node/M4-REPORT.md`):
   - 49 cases across trigonometry, sums, divisibility, arithmetic meaning, and traps.
   - **Wrong published: 0.**
   - 33 derived and correct, 4 true but incomplete, 5 refuted, 4 not-derivable handled, 3 rejected.
   - 24 of the 33 derivations appear only with reframing. The written-form search derives 9 trigonometric identities.
   - The Math node verifies the 10 trigonometric statements and does not take the sums, divisibility claims, or explanations.
5. **Decision:** wire it into `ask` as `Derive: <problem>` and `derive=`. The pilot supports that. Merging to `main` needs the owner's approval. The four incomplete true statements (sum of squares, a general product, difference of squares, a short power) stay open as follow-ups.

6. **Proof methods** (2026-12-01; benchmark frozen at `c474f4c` before any code; implemented at `b618c49`; results in `docs/research/derive-node/M6-REPORT.md`: 19/20 true derived, 11/11 refuted, 0 wrong). Rewriting and residues cannot prove
   classical theorems that need a method: induction, a prime parameter, or contradiction. Milestone 6 adds three
   methods, each a sequence of checked steps:
   - **Induction.**
     - Divisibility: a base case, then E(n + 1) = c·E(n) + F(n), where F(n) is a multiple of m. This covers
       exponentials in n, which residues cannot handle.
     - Sums: a base case, then C(n + 1) − C(n) = T(n + 1).
     - Every identity is checked exactly, and the coverage is "every integer n ≥ n₀".
   - **A prime parameter.**
     - `binomial(p, k)` is divisible by p: k·C(p, k) = p·C(p − 1, k − 1) is checked exactly, then Euclid's lemma
       applies.
     - Fermat's little theorem: induction on a, with the binomial theorem and that lemma.
     - False variants (composite p, a**(p − 1) − 1) are refuted by search.
   - **Contradiction.**
     - Euclid's construction p₁⋯pᵣ + 1 for "infinitely many primes".
     - For the irrationality of an n-th root, x**n = m·y**n with gcd(x, y) = 1. For square roots, the descent uses
       "m divides x² implies m divides x", which is checked by residues modulo the squarefree part. For other roots,
       the argument uses exponents in the prime factorization.
   - **Lemmas and sources.**
     - A step that uses a lemma not proved in the engine names it, labelled `curated`, in `lemmas`. The lemmas are
       Euclid's lemma, the binomial theorem, the principle of induction, lowest terms, and unique factorization.
     - OpenStax definitions are cited where the knowledge base has them: prime number, prime factorization.
   - **Schemas are not discovery.**
     - The methods are general within their schema: any modulus and any exponential base for induction, and any
       radicand for roots.
     - Euclid's construction is built in, not found by the engine. A qualified claim such as "infinitely many twin
       primes" has no construction and stays incomplete.
   - **Benchmark:** `docs/research/derive-node/benchmark_m6_cases.json` (35 cases), with configurations `full`,
     `no_proof_methods`, and one method removed at a time.

## References

- G. Pólya, *How to Solve It*, Princeton University Press, 1945.
- A. Newell and H. A. Simon, *Human Problem Solving*, Prentice-Hall, 1972.
- C. A. Kaplan and H. A. Simon, "In search of insight", *Cognitive Psychology* 22(3), 374–419, 1990.
- M. Willsey et al., "egg: Fast and extensible equality saturation", POPL 2021: rewriting with e-graphs, a possible
  engine for `derive_connect`.
- K. Yang et al., "LeanDojo: Theorem proving with retrieval-augmented language models", NeurIPS 2023: retrieval for
  premise selection, the closest research analogue to `derive_unfold`.

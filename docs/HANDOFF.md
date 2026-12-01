# Handoff: CPU-LLM state and next work (2026-11-30)

Read this first, then `AGENTS.md` (how to call the engine) and `README.md`. Everything below is committed and pushed
to `insightitsGit/cpullm`.

## 1. Branches: where things are

```
main (Math node 2026-11-30; Derive milestones 1–4 2026-12-01) ──► research/derive-node (Derive milestone 5 and later)
```

**Start from `research/derive-node`** for the Derive node. It contains all of `main`.

| Branch | What it has | State |
|---|---|---|
| `main` | Released work up to 1.16.0, plus: Frontier/Deepen v2 (screening, `lead_status`, composition gate, variable typing, free-form Deepen, arXiv prior-art reviewer, axiom sources, scale warnings); usability (`unavailable` status, `state_dir`, `cpu-llm-doctor`, `cpu-llm-ask`, `cpu_llm.results`); source-backed percentage comparisons (owner's commit); quantum computing corpus and research leads QC-1 to QC-7; preprint with Zenodo DOI 10.5281/zenodo.24453546 | Stable; tests green apart from 3 known failures |
| `research/math-node` | **Arithmetic bug fixes** (exact big numbers, exact square roots, no answers to equations) and the **Math node** (`compute=`, `Math:` prefix, natural forms): exact computation published only after an independent check | **Merged into `main`** on 2026-11-30. Merged `main` result: 1,476 passed with the 3 known failures; math benchmark 42/42, 0 wrong. The branch can be deleted |
| `research/derive-node` | **Derive node** milestones 1–4: OpenStax first-edition definition knowledge base, cited derivations, reframing, and the frozen pilot | **M1–M4 merged into `main`** (2026-12-01, up to `da55c47`). **M5 open**: wire `Derive:` into `ask`. The branch also holds four later commits with electricity-discovery outputs, Bitcoin research scripts and reviews, and binary appliance state (`dff188c`…`d974a6a`). They are **not on `main`**, pending the owner's decision |
| `feature/frontier-deepen-v2`, `feature/quantum-computing-kb`, `paper/cpu-llm-preprint`, `feature/frontier-node` | Identical to `main` (all merged) | Can be deleted |
| `codex/*`, `dependabot/*` | Old or superseded (`codex/agent-source-comparisons` duplicates two commits already on `main`) | Leave or delete; do not merge |

## 2. Set up an environment

```shell
git clone https://github.com/insightitsGit/cpullm && cd cpullm && git checkout research/derive-node
python -m venv venv && . venv/bin/activate
pip install -e ".[prompt_nlp]" && python -m spacy download en_core_web_lg
# PostgreSQL with pgvector >= 0.7 (0.6 lacks subvector); e.g. docker compose up -d --wait postgres
export VECTORPRISM_PG_DSN='postgresql://vectorprism:vectorprism@127.0.0.1:5433/vectorprism'
export CPU_LLM_STATE_DIR="$PWD/.chorusgraph"      # local state; otherwise it depends on the working directory
export HF_HOME=<encoder cache> HF_HUB_OFFLINE=1     # all-mpnet-base-v2 cached once
python -m cpu_llm.doctor                            # checks database, pgvector, encoder, state dir, parser
python -m pytest -q -o addopts=''                    # expect 3 known failures (below)
```

**Pitfalls seen in this work:**
- **Scripts.** Put any script that creates an `Appliance` under `if __name__ == "__main__":`. Workers start with
  `spawn`, and both the appliance and the Math node use worker processes.
- **Database restarts.** In cloud containers PostgreSQL sometimes stops between sessions. Run `cpu-llm-doctor`;
  without a database, Frontier, Deepen, invention and CrossDomain now return `unavailable`.
- **Known test failures** that predate all of this work:
  - `test_cycle_composition.py` ×2;
  - `test_request_pipeline_benchmark.py::test_fresh_corpus_keeps_the_counts_and_drops_known_names`.
- **Generated README.** `PYPI_README.md` is generated: after editing `README.md`, run
  `python tools/build_pypi_readme.py`, or `tests/test_agent_docs.py` fails.

## 3. The Derive node: what exists

The idea comes from the owner: solve math by going back to definitions, and by changing perspective, since many
solutions come from redefining the problem. The design is in `docs/derive-node-design.md`, including theory,
pipeline, statuses, domains, evaluation and milestones.

| Piece | Where |
|---|---|
| Design | `docs/derive-node-design.md` (milestone status is recorded inline) |
| Extractor: OpenStax CNXML/MathML to candidate formulas, glossary entries and prose | `tools/openstax_rules.py` |
| Knowledge-base builder and loader | `src/cpu_llm/derive_kb.py`; rebuild with `tools/build_derive_kb.py <college-algebra-bundle@1e> <prealgebra-bundle@1e>` |
| Knowledge base (155 entries; every identity checked; book derivations as numbered steps) | `src/cpu_llm/data/derive_kb_openstax_1e.json` |
| Derive search: unfold, connect, check, answer, reframe | `src/cpu_llm/derive_node.py` (`derive(problem)`, `derive_reframe`, `format_derivation`) |
| Benchmark (M2) and results | `docs/research/derive-node/benchmark_m2.py`, `benchmark_m2_results.json` |
| Benchmark (M4), results, and report | `docs/research/derive-node/benchmark_m4_cases.json`, `benchmark_m4.py`, `benchmark_m4_results.json`, `M4-REPORT.md` |
| Tests | `tests/test_derive_kb.py`, `tests/test_derive_node.py` |
| Attribution | `THIRD_PARTY_NOTICES.md` (OpenStax section) |

**Licence rule.** Use OpenStax **first editions (CC BY 4.0)** only, from the `1e` branches of
`github.com/openstax/osbooks-college-algebra-bundle` and `osbooks-prealgebra-bundle`. The current 2e editions are
**CC BY-NC-SA** and must not be used. The builder refuses non-CC-BY sources. openstax.org itself may be blocked, but
the GitHub source repositories work.

**M2 results.** On the frozen benchmark:
- 22 of 22 true trigonometric problems were derived, with every step checked and cited;
- **0 wrong derivations**;
- 4 of 4 false statements were refuted with counterexamples;
- the ablation without the knowledge-base rules derived 0 of 22.

**M3.** Reframing is implemented: exponential form (curated; not in the extracted 1e modules), residue case splits, pairing, geometric series, telescoping, and repeated-addition explanations capped at 12 copies. The next milestone is the frozen pilot benchmark.

**After M4 (2026-12-01, `research/derive-node`):**
- residue proofs take moduli up to 100 and up to 3 variables;
- `Show <E> is prime` and `Check <claim> for <n> from <a> to <b>` (Goldbach, Collatz, Robin) are in
  `src/cpu_llm/derive_check.py`;
- the open-problem run is in `docs/research/derive-node/open-problems.md`.
- **Milestone 6, proof methods** (`src/cpu_llm/derive_proof.py`; `derive(..., proofs=True|False|set)`):
  - induction, a prime parameter (Fermat's little theorem), and contradiction (Euclid, root irrationality);
  - frozen benchmark: 19/20 true derived, 11/11 refuted, 0 wrong (`docs/research/derive-node/M6-REPORT.md`);
  - **open decision:** with proofs on, the frozen M4 scorer flags 19 cases. They are true results with
    `final_check: with_lemmas`, plus `7**n - 1` proved for n >= 0. The report lists the options.

The Derive node is on `main` as a Python API (`cpu_llm.derive_node.derive`) and is **not wired into `Appliance.ask`** yet; that is milestone 5.

## 4. Next work, in order

### Derive milestone 3: reframing (the change of perspective)

**Done** in `derive_reframe` / `derive(..., reframe=True)`. The written form is searched first. Each reframing below
is searched only when that is incomplete, and the receipt names the one that made the derivation possible.
`reframe=False` is the ablation. Details are in `docs/derive-node-design.md`.

The original requirements, kept here so the result can be checked against them:
- **Trigonometry:** exponential (Euler) form. Rules for sin and cos in terms of `exp(I*x)` are not in the 1e text
  extracted so far. Check `m51290`/`m51289` and other modules; if absent, add a `representation` entry labelled
  `curated`, never presented as a textbook quote.
- **Divisibility and parity:** n = 2k or 2k + 1, and residues mod n. Prealgebra provides divisibility, multiples
  and primes (`m53009`, `m53011`). A proof "for all n" is shown by a case split over residues, with each case
  checked symbolically. Label it as covering exactly those cases.
- **Sums and series:** pairing (Gauss), telescoping with partial fractions, and the arithmetic and geometric series
  formulas. The knowledge base already holds `S_n = n(a_1 + a_n)/2` and the geometric formulas as
  `definition_formula` entries with subscript symbol maps. `load_rules` currently skips entries with `symbols`, so
  extend it.
- **Arithmetic meaning:** "Multiplication is a way to represent repeated addition." (prose concept entry, m52998),
  for explanation steps only. Never compute big numbers by unfolding.

### Derive milestone 4: frozen pilot benchmark

**Done.** Cases frozen in `80af26f`, recorded run `f29e358`. The report is
`docs/research/derive-node/M4-REPORT.md`. The plan that was followed is
[docs/research/derive-node/M4-HANDOFF.md](research/derive-node/M4-HANDOFF.md).

- **Wrong published: 0** across every configuration.
- 33 derived and correct, 4 true but incomplete, 5 refuted, 4 not-derivable handled, 3 rejected (49 cases).
- 24 derivations exist only with reframing. The written-form search derives 9 trigonometric identities and none of the sums, residue proofs, or arithmetic explanations.
- The Math node verifies the 10 trigonometric statements with no citations. It does not take the sums, divisibility claims, or explanations.

### Derive milestone 5: decision and integration

The milestone-4 report recommends wiring Derive into `ask`. Add a pre-graph route like the Math node:
- `Derive: <problem>` and `ask(..., derive=...)`;
- registration in `flag_contract.py` (then regenerate `docs/prompt-flag-map.json`), `serve._ASK_FIELDS`,
  `docs/openapi.json`, `docs/agent-tool-schema.json`, `AGENTS.md`, `README.md` and `CHANGELOG.md`;
- statuses `derived`, `derived_approximate`, `incomplete`, `refuted` and `needs_clarification`;
- strict mode allows only `derived`.

The Math node's wiring is the template: see `pipeline.py` around `math_seed` and `tests/test_math_node.py`.

### Other open items

1. **Release 1.17.0.** The Math node is on `main`; Derive merges later, after milestone 5. Bump the version in
   `pyproject.toml`, `src/cpu_llm/__init__.py` and `docs/agent-tool-schema.json`, write
   `docs/releases/1.17.0*.md` following the 1.16.0 files, and build the wheel and sdist. The owner publishes to
   PyPI; never upload yourself.
2. **Math node follow-ups:**
   - a persistent worker to remove the ~2 s SymPy start-up per symbolic request;
   - nicer display (x³ instead of `x**3`);
   - ODEs;
   - primality proofs above 3.3 × 10²⁴.
3. **Source-comparison route** (`src/cpu_llm/source_comparison.py`, owner's work):
   - a database error during its lookup raises instead of returning `unavailable` (only `ValueError` is caught);
   - it scans every chunk per matching question, which should be bounded like the other routes.
4. **Frontier leftovers** (`docs/reviews/2026-11-26-frontier-deepen-v2/report.md`):
   - truncated terms ("universal quantum") still pass;
   - hub-only chains can be rated `testable`;
   - `screen` drops generic entries rather than demoting them;
   - `variable_types` lexicon gaps (MPQC).
5. **Research leads.** `docs/research/quantum-computing-leads.md` holds QC-1 to QC-7 with statuses. QC-7 (qudit
   barren plateaus) was refuted in a toy pilot for one operationalization: `docs/research/qc7-qudit-pilot/`.
6. **Preprint.** It is on Zenodo with DOI 10.5281/zenodo.24453546. arXiv submission waits for a `cs.AI`
   endorsement; the owner handles it, and the steps are in `paper/SUBMISSION.md`.

## 5. Working rules that applied in this project

- **Ask the owner first** before merging to `main`, before publishing to PyPI, and before changing an existing
  node's output.
- **Never present unverified output as fact.** This covers hypotheses, leads and `derived_approximate` steps.
  Report wrong-answer counts and failures plainly.
- **Freeze benchmarks before running,** and include negative controls and an ablation.
- **Check the licence of every external source,** and record attribution in `THIRD_PARTY_NOTICES.md`.
- **Commits:**
  - end commit messages with the attribution lines the environment provides;
  - put no model identifiers in commits or code;
  - commit and push often.

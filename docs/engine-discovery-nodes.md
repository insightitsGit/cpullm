# Engine discovery / hypothesis nodes (what we drive — no bridge)

All of these are the engine's own nodes. We call them directly; we do **not** build an external ABC bridge.
Every one emits `UNVERIFIED_HYPOTHESIS` with `promotion: blocked` and never writes to the index.

| Node | How to call | What it does |
|---|---|---|
| **Frontier** | `ask("Frontier: <anchor>.", frontier={screen, deepen_top, limits})` | Reads one authorized snapshot, extracts typed relations from the ingested **prose** (spaCy dependency parse), enumerates chain/convergent/divergent relation combinations, filters abductive → deductive → pre-thinker, ranks 10–50 hypotheses, runs Deepen on the top `deepen_top`. `screen` keeps a novelty-reviewed shortlist. (`frontier.py`) |
| **conceptual_frontier** (the *synthetic / analogy frontier*) | `app.conceptual_frontier(topic)` | Bounded **analogy → abduction → argumentation** pilot over a scoped retrieval snapshot: builds structural mappings between a target and analogous source relations and proposes cited candidates. (`conceptual_frontier.py`) |
| **Deepen** | `ask(deepen=<hypothesis obj|text>)` | Evidence for/against each link, source predictions, existing setups, confounders, and a test plan; `novelty=True` scans the snapshot for overlap. (`deepen.py`) |
| **Discovery Synthesis** (Design 03) | `ask(<q>, orchestration={"synthesis":"always"})` → `discovery.synthesis` capability | Freezes a snapshot, runs Frontier + Invention independently, clusters, then **evolves** hypotheses over generations (recombination, alternative mechanisms, competing explanations), hard gates, optional Deepen, corpus-novelty scoring, diversity-preserving selection. (`compound/discovery/synthesis.py`) |
| **Invention** | `ask(invent=True)` | Taxonomy-driven invention node. (`invention.py`) |
| **CrossDomain** | `ask("CrossDomain: <topic> using KBs: a, b")` | Joins structured claims across named knowledge bases; can invoke a numeric Constraint Check. (`cross_domain.py`) |
| **hypothesize** | `app.hypothesize(topic)` | Composes screened Frontier + conceptual_frontier, evaluates each with the 18-node reasoning panel + math checker, ranks. (`hypothesize.py`) |
| **reason_about** | `app.reason_about(subject, relation, object, context=True)` | Runs the applicable conceptual nodes (logic / uncertainty / structural families) on one claim; advisory. (`compound/discovery/reasoning_panel.py`) |
| **Nammade** | `ask(nammade=True)` / `Nammade: <q>.` | Channel-equilibrium scan over authorized spans; the abductive bridge is a post-stage on Research/Investigate/invention/hypothesis routes. (`nammade/`, `abductive_bridge.py`) |
| **cycle_search** | `ask(cycle_search={seed, limits})` | Explicit loop: snapshot → explore → compose → verify, composing source clauses in path order. (`cycle_exploration.py`, `cycle_composition.py`) |
| **reasoning_recovery** | `app.reasoning_recovery(topic)` | Multi-node conceptual recovery when deterministic engines/Frontier find nothing; graded, source-cited leads. |

## How we use them in the survey (`tools/research/open_problems/survey50.py`)
Per topic: fetch a real corpus (PubMed or arXiv) → ingest as cited `SourceDocument`s → **Frontier**
(screened, deepen_top=5) + **conceptual_frontier** (synthetic/analogy). Logs + raw receipts per topic.
Discovery Synthesis and Deepen are driven on the strongest topics in follow-up runs (they are heavier).

## What we do NOT do
No external ABC bridge, no hand-built seed edges, no fabricated leads. The relations come from the
ingested literature; the hypotheses come from the engine's nodes; novelty/validation is checked separately.

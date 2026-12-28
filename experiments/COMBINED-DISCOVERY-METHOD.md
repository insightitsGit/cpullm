# Combined LLM + CPU-LLM Discovery-and-Resolve Method

**Status:** Method specification (v1) · **Scope:** simulation/code-provable domains (AI/ML, physics, quantum)
**Owner:** Amin Parva (Independent Researcher) · **Date:** 2026-12-20

> **One sentence.** Use the CPU-LLM evidence engine to *ground* candidate hypotheses (cited,
> deterministic, relation-structured) and an LLM to *reason* over them (mechanism, sharpening,
> prototype design, write-up), then **resolve the surviving hypothesis by simulation or code** —
> never by assertion — and publish only what the simulation shows, with the method as the
> contribution.

---

## 0. Why this method, and why "combined"

Two tools, different failure modes:

- **CPU-LLM** is a CPU-first *evidence engine*, not generative. Every relation it extracts is tied
  to a verbatim source quote; its Frontier/Deepen nodes recombine those relations deterministically
  and label every output `UNVERIFIED_HYPOTHESIS`. It cannot hallucinate a citation, but it also
  cannot reason beyond the prose it ingested, and it is weak where the literature is not
  mechanism-dense.
- **An LLM** reasons fluently about mechanism and designs experiments, but will invent plausible
  claims and citations and cannot show its evidence.

**Combined, each covers the other's gap:** the engine supplies grounded, cited, structurally-novel
*candidates*; the LLM supplies mechanism reasoning, hypothesis sharpening, and a concrete
simulation design; and the **simulation renders the verdict**. We credit the combination, not
either tool alone. The human judges and approves at each gate.

This replaces the earlier CPU-LLM-only framing. The engine's "did it alone" story was never the
strongest one; the strongest one is *a grounded candidate that a simulation then confirms or kills.*

## 1. Non-negotiable principles (carried from prior runs)

1. **Resolution is by simulation or code, not by claim.** A hypothesis is `UNVERIFIED` until a
   deterministic, reproducible simulation supports or refutes it. We only work topics we can
   actually resolve this way (hence: AI/ML, physics, quantum — not wet-lab biomed).
2. **No overclaiming.** Report what the simulation shows, with CIs; state what was *not* tested as
   "not done," never as done. If a result does not replicate under a cleaner protocol, say so.
3. **The LLM is a contributor, not the final authority.** Its mechanism story is a hypothesis about
   the hypothesis; the data decide.
4. **Finding a known idea is a WIN, not a failure.** If novelty search shows the engine
   re-derived published science, that is *engine-validity evidence* (record it as CONVERGENT), not
   a dead end. Only genuinely novel + testable leads go to a full simulation campaign.
   **The NOVELTY GATE is now a hard gate** (see `NOVELTY-GATE.md`), run at two points — *before* prototyping
   (kills saturated leads early) and *before* posting (final label). Lesson from the all-16 audit: **topic salience
   correlates with saturation** — a lead sourced from a hot web debate is near-certain to already be published, so
   "hot topic" is a *negative* novelty signal. Novelty lives in quiet cross-literature joins.
5. **Provenance is kept end to end** — corpus → Frontier/Deepen receipt (with citations) →
   novelty check → simulation code + raw data → write-up. Everything is reproducible.
6. **No automatic promotion** of a hypothesis into a factual claim or into the engine's KB.

## 2. Topic selection — what counts as a good match

A topic qualifies only if it satisfies **all** of:

| criterion | test |
|---|---|
| **Simulation-provable** | the decisive experiment runs as code on CPU (small models, toy systems, numerical simulation) — no wet lab, no cluster required for the pilot. |
| **Mechanism-dense literature** | arXiv/preprint prose carries reusable causal sentences; proxy = **≥ ~0.8 relation edges/abstract** and the anchor is a frequent subject/object of extracted causal edges. (AI/ML qualifies; pure physics/materials prose is often too results-oriented — check per topic.) |
| **Connection-shaped** | answerable as "A–B and B–C known ⇒ A–C candidate," or a mechanism transferred across settings — the shape Frontier is built to find. |
| **Falsifiable & sharp** | the lead is a *mechanistic interaction or joint-constraint*, not vague co-variation ("X and Y move together" is too weak). |
| **Novelty-measurable** | we can score the prior-literature gap (co-occurrence search) to flag genuinely under-explored combinations. |
| **Not merely salient** | prefer **quiet cross-literature joins** over hot/trending debates. Salience correlates with saturation: a famous, heavily-discussed question is almost certainly already resolved in a paper the public discussion has not caught up to. Hot topic = negative novelty signal (see `NOVELTY-GATE.md`). |

**Anchor rule (hard-won):** Frontier needs the anchor to be a *relationally active mechanism/quantity
term* (e.g. "weight norm," "training speed," "interference"), **not** a broad field or disease label.
A bad anchor is the most common cause of a 0-hypothesis run.

## 3. The pipeline (stages and gates)

```
(A) Corpus build        -> (B) Ingest + coverage gate -> (C) CPU-LLM Frontier/Deepen (ground)
   -> (D) LLM reasoning panel (sharpen + mechanism)   -> (E) Novelty check (independent)
   -> (F) Human triage gate -> (G) Simulation/code resolution -> (H) Honest write-up
```

**(A) Corpus build.** Fetch a real, provenance-kept corpus (arXiv for AI/physics) of ~100 abstracts
for the anchor. Automated extraction only — no hand-curation of the facts.

**(B) Ingest + coverage gate.** Ingest as cited `SourceDocument`s; run `validate_kb`. Proceed only if
`engine_readiness.topic_document_share ≥ 0.70`. **This gate is a retrieval pre-flight, not hypothesis
validation** — it tells you the corpus actually covers the anchor, nothing more. Below threshold:
fix the corpus/anchor, don't force it.

**(C) CPU-LLM grounding.** Run Frontier with `screen=True` + Deepen on the shortlist. Keep every
receipt (`frontier_raw.json`, `DEEPEN.json`) with citations and `lead_status`. Act on `lead_status`:
only `testable` leads carry a ready experiment; `contested_tension`/`needs_semantic_resolution` get a
resolve-first plan; `coverage_gap` means add sources.

**(D) LLM reasoning panel.** For each surviving grounded candidate, the LLM: (i) restates the
mechanism precisely, (ii) sharpens it into a quantitative, falsifiable prediction, (iii) names the
confounders, (iv) **designs the minimal simulation** that would confirm or kill it, (v) pre-registers
the pass/fail criterion. The LLM may only build on the engine's cited premises — it does not import
outside "facts" without marking them.

**(E) Novelty check (independent).** A separate co-occurrence / literature search (no engine state)
scores whether the *combination* is already published. Three outcomes, all recorded:
`CONVERGENT` (re-derives known science → engine-validity win, archive), `KNOWN/WEAK` (drop),
`NOVEL+TESTABLE` (advance).

**(F) Human triage gate.** Human approves which `NOVEL+TESTABLE` lead gets a simulation campaign.

**(G) Simulation/code resolution.** Build the smallest faithful simulation. Resolve against the
pre-registered criterion. Report effect sizes with CIs over seeds. Prefer held-out / independent
checks. A real-setting check (a step up from the toy) is a bonus and often reveals the scope boundary
— which *is* a finding.

**(H) Honest write-up.** README + figures + PDF. State the method (engine grounded, LLM reasoned,
simulation decided), the result with CIs, and an explicit "not yet done" list. Keep the
`UNVERIFIED → tested` provenance visible.

## 4. Operational rules (lessons already paid for)

- **One topic per process.** Separate namespace + state_dir per topic; never interleave — combined
  runs fail.
- **Never oversubscribe CPU.** Run torch/simulation jobs **sequentially**; two 4-thread jobs on 4
  cores thrash to a standstill. Launch solo, poll the log, then start the next.
- **Match the thing you claim to measure.** When re-running a prior result, keep the *original*
  configs and change only the measurement (more seeds, finer eval). Changing a hyperparameter
  (e.g. weight decay) is a *different experiment*, not a stricter version — a mistake we made and
  corrected on the grokking revision.
- **Measurement floor:** evaluate often enough that the response isn't quantized (a "0-SD" cell is a
  red flag for coarse evaluation, not a real zero).
- **Write results incrementally** (flush per run) so a kill/restart never loses a sweep.
- **Stats:** rank measures over level-means for monotonic sweeps; report interactions as effect
  sizes with bootstrap CIs; avoid Pearson-over-pooled-runs and unstable partial correlations.

## 5. Roles at a glance

| step | CPU-LLM | LLM | Human |
|---|---|---|---|
| ground candidates | ✅ Frontier/Deepen, cited | — | — |
| sharpen + mechanism | — | ✅ reasoning panel | — |
| novelty | ✅ (co-occurrence) | ✅ (interpret) | approve |
| design simulation | assists | ✅ | approve |
| resolve | — | writes code | ✅ run/verify |
| decide | — | — | ✅ |

## 6. Deliverables per run

1. `output/.../<topic>/` — corpus, Frontier/Deepen receipts, coverage report, novelty check.
2. `tools/research/.../<topic>/` — simulation code (sweep, analyze, plot), all reproducible on CPU.
3. `experiments/<topic>/` — README, figures, PDF; status line, honest scope, "not yet done" list.
4. A ledger row: engine lead → novelty verdict → simulation outcome.

## 7. First application (pilot)

**Optimizer × architecture interaction on training dynamics** — a sharp, simulation-provable AI
anchor that builds directly on the validated grokking/Muon line. Candidate anchors for the Frontier
run: *weight norm*, *training speed / grokking onset*, *sharpness*. Fully CPU-simulable with small
models, same recipe that produced the grokking and superposition results.

Alternatives held in reserve: in-context-learning emergence conditions; low-precision/quantization
training dynamics; (physics) tight-binding thermoelectric bandstructure × bridge-length on ZT.

## 8. What this method deliberately excludes

- Wet-lab-only domains (most biomed): the engine finds its *best* leads there, but we cannot
  *resolve* them ourselves, so they are out of scope for this simulation-first method (they remain
  valid as an expert-triage hypothesis shortlist, a separate deliverable).
- Pure-math proof targets: the engine cannot prove theorems; out of scope.
- Any claim the simulation did not test.

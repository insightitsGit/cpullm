# Discovery protocol — one isolated run per topic

**Why this exists.** Batching many phenomena into a single sweep failed: it hid *why*
each run was empty and mixed off-topic corpora together. The KB-validation diagnosis
(`experiments/ai-training-dynamics-scan/`) showed the empty runs were a **retrieval**
failure — the corpus was not about the anchor — not an engine failure. So every topic
now gets its **own isolated run** with a mandatory **coverage gate** before any Frontier
compute is spent.

Non-negotiable: **one topic = one process = one namespace = one `state_dir` = one set of
receipts.** Never run two topics in the same process. Never reuse a `state_dir` across
topics.

---

## The pipeline (same steps for every topic)

### Step 0 — Preconditions
- PostgreSQL + pgvector must be up on port 5433. If `connection refused`, restart it:
  ```
  su postgres -c "/usr/lib/postgresql/16/bin/pg_ctl -D /tmp/pgdata/db -l /tmp/pgdata/log -o '-p 5433' -w -t 60 start"
  PGPASSWORD=vectorprism psql -h localhost -p 5433 -U vectorprism -d vectorprism -c "select 1"
  ```
- `VECTORPRISM_PG_DSN=postgresql://vectorprism:vectorprism@localhost:5433/vectorprism`

### Step 0.5 — Harvest a STATED open problem (the SOURCE — do not skip)
**Bug this fixes (2026-12-29):** web search finds what EXISTS; it is blind to what is ABSENT, so it can
novelty-check but it cannot problem-FIND. Reverse-engineering a hypothesis from hot topics only ever
yields already-answered or re-derived claims (why the gate kept saying KNOWN). Do not invent the
problem — **harvest one that an author explicitly declares unsolved.**
```
python tools/research/open_problems/open_problem_harvester.py --mode listing  --category cs.LG --max 25
python tools/research/open_problems/open_problem_harvester.py --mode futurework --id <arxiv_id>   # pull "future work / remains open" sentences
python tools/research/open_problems/open_problem_harvester.py --mode scan --query 'abs:"<topic>"'  # strict abstract scan
```
- Prefer the engine's Frontier node (Step 2) when Postgres is up; the harvester is the source when it is
  not, and a cross-check when it is.
- Take only **author-certified** gaps ("remains future work", "we leave…", "an open problem", unsolved
  benchmark headroom). A hot discussion is NOT a source.
- **"Unrun" ≠ "unknown" (2026-12-29 lesson, Tsetlin):** a "future work" statement splits into
  (a) genuinely open (answer unknown) and (b) merely unsystematized (answer expected or designed-in,
  nobody mapped it). Prefer (a). At Gate A/B always ask: *is the answer already implied by existing
  results or the method's design rationale, even though the experiment was never run?* If yes, it is
  CONVERGENT even though it is "unpublished" — a quantification, not a discovery.
- The anchor for Steps 1–2 is then the mechanism inside the harvested statement, not a topic you picked.

### Step 1 — Choose a tight, low-polysemy anchor + query
- The anchor is one **relationally-active mechanism phrase**, not a broad label
  (lesson: `glioblastoma`→0 vs `temozolomide resistance`→40; `sharpness`→36 scoped vs
  the label `edge of stability`→9).
- The query must **exclude other fields that reuse the word**. Use arXiv field syntax and
  restrict categories so physics/math senses are dropped:
  ```
  all:"<anchor>" AND (cat:cs.LG OR cat:cs.CL OR cat:cs.AI OR cat:cs.NE OR cat:stat.ML)
  ```
  (e.g. `superposition` without a category filter pulls quantum physics; with `cat:cs.*`
  it is feature-superposition in mechanistic interpretability — the sense we want.)
- Target ~130 abstracts.

### Step 2 — Retrieve + ingest + **coverage gate** (one command)
```
python tools/research/open_problems/frontier_discovery.py "<anchor>" "<query>" 130 --arxiv
```
This fetches, ingests into `frontier_<anchor>`, then runs `validate_kb(anchor)` and
**gates on topic coverage before Frontier runs**:

- **Gate metric:** `topic_document_share` — the share of documents that mention the anchor.
- **Pass:** `topic_document_share ≥ 0.70` → Frontier runs automatically.
- **Fail:** `< 0.70` → Frontier is **skipped**; `gate.json` records why. Tighten the query
  (less-polysemous anchor, narrow categories, require the phrase in the abstract) and
  re-run. `--gate=<x>` overrides the threshold; `--force` runs Frontier on a starved corpus
  (only to document a negative — not for a real attempt).

Calibration from the diagnosis (do not treat relation count as the signal — it misleads):

| topic | coverage | relations | outcome |
|---|---:|---:|---|
| grokking | 0.73 | 107 | ✅ real finding |
| double descent | 0.73 | 89 | partial lead |
| superposition (old) | 0.18 | 109 | 0 hyps |
| polysemanticity (old) | 0.25 | 117 | 0 hyps |

> For a single rare-word anchor (`grokking`, `polysemanticity`) the coverage number is a
> strict, trustworthy signal. For a common multi-word anchor (`edge of stability` →
> stems {edge, stability}) coverage can be lenient, so also read Frontier's `scoped_edges`
> from the receipt: < ~15 scoped edges means the corpus is still too thin to chain.

> **What the gate is and is NOT.** The gate is a *retrieval pre-flight* — it predicts only
> whether Frontier will produce output from this corpus. It says **nothing** about whether
> a produced hypothesis is true or novel. Never treat a gate PASS as validation of a lead;
> validation happens only at Steps 5–6 (independent novelty search + prototype). A gate
> FAIL is also not proof a topic is barren: before abandoning it, re-run Frontier
> **unscreened** (`screen=False`, wide limits — see `probe_unscreened.py`) to confirm
> nothing was merely hidden by the conservative screen.

### Step 3 — Frontier diagnostics (from the receipt)
Read `output/open_problems/frontier_<anchor>/frontier_raw.json`. Record:
`status, relation_edges, scoped_edges, candidates, passed, rejected`, and the top
`UNVERIFIED_HYPOTHESIS` entries with each `check.lead_status`.
Only `testable` leads carry a ready experiment design.

### Step 4 — Deepen the testable leads
```
python tools/research/open_problems/deepen_leads.py --dir output/open_problems/frontier_<anchor> --anchor "<anchor>"
```
Record `links` (evidence_for + support quotes), `confounders`, `test_plan`, `predictions`.

### Step 5 — NOVELTY GATE (hard gate A — before any prototype)
**See `NOVELTY-GATE.md` for the full procedure.** This is now a hard gate, not a soft check: most leads should die
here, and a saturated lead must **not** reach Step 6.

1. Pre-screen: `python tools/research/open_problems/novelty_gate.py "<claim>" --terms "<key,terms>" --out verdict.json`
   (arXiv + Crossref closest titles).
2. Authoritative web-search on the **specific claim** (not the topic). Reject category errors and anything already
   directly studied.
3. Assign a verdict: **NOVEL+TESTABLE** (proceed) · **CONVERGENT ✓** (engine-validity win, stop — do not post as new) ·
   **KNOWN/WEAK** (drop) · **TENSION** (needs resolution, not one experiment).

**Red flag (treat as near-certain prior art):** the topic came from a *hot/trending web debate*, or it is a single
famous phenomenon rather than a cross-literature join. Salience correlates with saturation — see NOVELTY-GATE.md.
Only **NOVEL+TESTABLE** proceeds to Step 6.

### Step 6 — Cheap verification (only if a testable mechanism survives)
Design and run the smallest experiment that could falsify it (as we did for grokking:
2×2 factorial + robustness). Report direction and magnitude honestly.

### Step 7 — Record honestly + commit
Add `experiments/<anchor-slug>/README.md` with the outcome, labelled as one of:
**empirical finding** / **unverified hypothesis** / **honest negative**. Keep negatives —
they calibrate the method. Commit with the required trailers; push to the dev branch.

### Step 8 — NOVELTY GATE (hard gate B — before anything goes public)
Before any PDF/artifact/LinkedIn post/preprint, re-run the novelty gate (`NOVELTY-GATE.md`) against a **fresh** search
(the literature moves). Publishing as a *discovery* requires a confirmed **NOVEL+TESTABLE** verdict at post time.
Anything else is posted — if at all — only with an explicit **replication / already-known** label, never as new.

---

## Rules carried into every run
- Everything Frontier/Deepen produces is `UNVERIFIED_HYPOTHESIS` (promotion blocked); never
  present as fact. Keep citations.
- Biomed leads are research hypotheses for expert triage, **not medical advice**.
- No user identity/email sent to arXiv/NCBI (generic tool name `cpullm-research` only).
- The machine proposes and grounds; the human judges; data decide.

---

## Run queue (this phase) — execute one by one

Retry the phenomena that came back empty, now with tightened, category-restricted
retrieval and the gate. Each row is a separate process; do not start the next until the
current one's outcome is recorded.

| # | anchor | tightened query | prior coverage | status |
|---|---|---|---:|---|
| 1 | superposition | `all:superposition AND (cat:cs.LG OR cat:cs.CL OR cat:cs.AI OR cat:cs.NE)` | 0.18 | ✅ gate PASS 0.985 (D→B), 36 scoped, **8 hyps** (was 0) — no `testable` (6 needs_semantic_resolution, 2 needs_review); diagnosis confirmed |
| 2 | polysemanticity | `(all:polysemanticity OR all:polysemantic) AND cat:cs.*` | 0.25 | ⛔ gate FAIL ×2 (0.561 as `polysemanticity`; 0.638 as `polysemantic`) — low-density mention term, not a paper through-line; cluster is covered by the superposition run. Gate blocked both doomed Frontier runs. |
| 3 | neural collapse | `abs:"neural collapse" AND (cat:cs.LG OR cat:stat.ML OR cat:cs.CV)` | 0.53 | ✅ gate PASS 1.0 (D→B), 28 scoped, **2 hyps** (was 0) — no `testable` (1 needs_review, 1 needs_semantic_resolution); NC-as-common-cause-of-flatness+generalization is near-literature |
| 4 | edge of stability | `abs:"edge of stability" AND (cat:cs.LG OR cat:stat.ML)` | 0.42 | ✅ gate PASS 0.952 (D→B), 22 scoped, **2 hyps** (was 0) — no `testable` (1 needs_review, 1 needs_semantic_resolution) |

**Phase outcome.** The coverage gate is confirmed as a reliable, cheap pre-flight
predictor. Every previously-empty topic that could clear it produced real engine output
once retrieval was tightened (superposition 0→8, neural collapse 0→2, edge of stability
0→2), and the gate correctly blocked the one intrinsically low-density anchor
(polysemanticity, 0.56/0.64) before any Frontier compute. **But coverage gates the
*quantity* of hypotheses, not their *actionability*:** across all four AI-mechanistic
phenomena the leads are `needs_semantic_resolution` / `needs_review` / contested tensions
— genuine research debates, not ready single experiments. None reached grokking's
`testable` bar. Lesson added to the method: `topic_document_share` and
`lead_status=testable` are independent gates; a well-covered topic can still yield only
tensions. Grokking remains the standout.

Update the `status` column as each run completes (gate pass/fail, scoped edges, testable
leads, final outcome).

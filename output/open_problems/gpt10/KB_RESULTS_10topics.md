# GPT-10 — CPU-LLM engine results (corpus → validate_kb → Frontier{screen,deepen})

Date 2026-12-29. This supersedes the earlier web-only triage's "0 leads", which was an
**artifact**, not a finding. Two bugs on my side suppressed the engine:
1. The CPU-LLM engine never ran — PostgreSQL/pgvector was down. The earlier pass was web search +
   reasoning only.
2. When first wired up, I ran the driver with `python3 -I` (isolated mode), which drops
   user site-packages so spaCy failed to import -> the relation extractor fell back to **regex**,
   starving Frontier (1 candidate, 0 hypotheses on Topic 7).

Fix: started Postgres 16 + pgvector 0.8.0 (`cpu-llm-doctor` all-green), ran the audited pipeline
WITHOUT `-I` so the spaCy `en_core_web_lg` dependency parser does the relation extraction, 60
arXiv abstracts per topic. Grokking sweep paused during the run to free CPU, then resumed.

## Engine lead counts (real)

| # | Topic | docs | grade | cov | relations | candidates | Frontier leads | status |
|---|-------|------|-------|-----|-----------|------------|----------------|--------|
| 1 | long-horizon agent reliability | 60 | B | 1.00 | 91 | 110 | 4 | shortage |
| 2 | agent prompt injection provenance | 60 | B | 1.00 | 68 | 77 | **11** | hypotheses |
| 3 | agent evaluation reliability | 60 | B | 1.00 | 45 | 52 | 1 | shortage |
| 4 | agent memory retrieval | 60 | B | 1.00 | 66 | 15 | 1 | shortage |
| 5 | world model prediction | 60 | B | 1.00 | 87 | 50 | 3 | shortage |
| 6 | adaptive inference compute | 60 | B | 0.95 | 77 | 134 | 1 | shortage |
| 7 | mechanistic interpretability causal validation | 60 | B | 1.00 | 43 | 1 | **0** | insufficient_evidence |
| 8 | model collapse synthetic data | 46 | B | 1.00 | 65 | 142 | **13** | hypotheses |
| 9 | clinical AI agent safety | 60 | B | 1.00 | 91 | 21 | 1 | shortage |
| 10 | inference energy efficiency | 60 | B | 1.00 | 101 | 29 | 4 | shortage |

**Total raw Frontier leads: 39** (vs the earlier web-gate's "1 survivor"). Every entry is
UNVERIFIED_HYPOTHESIS, promotion=blocked, with grounded citations (dependency-parsed relations +
exact source quotes + chunk hashes). Receipts: `output/open_problems/gpt10/kb/t*/frontier_raw.json`.

## Honest quality read (leads != articles)
These are **raw Frontier candidates**, not finished hypotheses:
- Most are co-dependency / interaction shells: "X and Y may move together because both depend on
  Z", "X and Y may interact in their effect on Z". Grounded in real quotes, but shallow.
- `lead_status` is not yet "testable" for the shown entries — they lack a ready experiment design
  until Deepen runs on them. Seven topics returned `shortage` (engine hit an evidence/budget stop
  with few survivors); only T2 and T8 returned the clean `hypotheses` route.
- So 39 raw candidates is the engine's *generation* count, not a count of buildable articles. The
  buildable count comes only AFTER Deepen (test plan + lead_status) + novelty screen + our
  CPU method-fit.

## What changed vs my manual triage (the lesson)
The engine's fertility is almost INVERSE to my earlier manual gate:
- **T2 agent-security (11)** and **T8 model-collapse (13)** are the richest — yet I had
  method-fit-killed T2 and declined T8's core. The engine found grounded, contentful relations
  there (T8: siloed selection accelerates collapse; perplexity/"surprise" as a collapse driver;
  mutual-reinforcement Matthew effect; domain-shift severe-mismatch -> collapse+hallucination).
- **T7 (my sole "survivor")** is the one the engine finds LEAST fertile (0, insufficient_evidence).
This is the direct vindication of the push-back: trust the engine over a surface gate.

## Next step (not yet done)
Deepen the top candidates on the richest topics (T8, T2, then T1/T5/T10) to get test plans +
`lead_status`, then run the novelty/prior-art gate and our CPU method-fit on the `testable` ones.
That yields the real buildable-article count. T8 and T2 are the priority veins.

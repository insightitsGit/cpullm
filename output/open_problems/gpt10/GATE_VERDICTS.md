# GPT-10 — full pipeline applied to all 39 engine leads (gates + benchmark rows)

Date 2026-12-29. Inputs: `kb/t*/frontier_raw.json` (Frontier+Deepen), routed by `route_leads.py`.
Every lead is UNVERIFIED_HYPOTHESIS. This is the SOP (REALISTIC-PIPELINE v2) run on ALL leads.

## Funnel (39 leads)
| Stage | Count |
|---|---|
| Frontier candidates generated (10 topics) | 631 |
| Frontier leads (post-screen) | **39** |
| Deepen `lead_status` = `testable` | 3 |
| Deepen `lead_status` = `needs_semantic_resolution` | 33 |
| Deepen `lead_status` = `needs_review` | 3 |
| Clear Gate 1 (prior-art: novel) + Gate 2 (KIND) + Gate 4 (CPU method-fit) | **0** |

## The 3 testable leads — Gate 2 + method-fit verdicts
All three are co-dependency shells (KIND = correlation), and each needs a real system we cannot
close on CPU.
- **t04** "memory-augmented LLM agents and reliable forgetting co-move because both depend on
  retrieval." KIND=correlation (Gate 2 FAIL: not a mechanism/measurement). Needs a real LLM-agent
  memory system (method-fit FAIL). Engine falsification is a decorrelation check, not a mechanism.
- **t09** "assessment of reliability and serious safety co-move because both depend on
  limitations." Barely-specified; clinical; safety-restricted; needs real clinical data
  (method-fit FAIL).
- **t10** "prediction mechanism x dependence interact on energy efficiency." Most contentful
  (non-additivity test), but needs real inference-hardware energy profiling (method-fit FAIL;
  not a CPU scientific closure).

## The contentful T8 (model-collapse) leads — Gate 1 verdict
Highest novelty scores (0.68), but the citations show they **restate published findings**:
- "iterative fine-tuning + siloed selection jointly drive collapse" <- cites *"iterative
  fine-tuning ... causes model collapse"* (2610.01493) AND *"we theoretically prove siloed
  selection accelerates collapse"* (2606.13732). A conjunction of two proven results.
- "mutual reinforcement accelerates collapse", "perplexity/surprise drives collapse",
  "domain mismatch -> collapse+hallucination" — each is the cited paper's own stated result.
- Gate 1 = ALREADY-ESTABLISHED (T5-convergent); overlaps our prior model-collapse work (Disc #5).
The only un-stated part ("effects compound" / super-additivity) is exactly what Deepen flagged
`needs_semantic_resolution` (is it the same "collapse"? no evidence of super-additivity).

## The 33 needs_semantic_resolution — not ready (resolve-first, not experiments)
Shared-head-noun ambiguity: the engine cannot confirm the linked term names the same quantity
across the two source papers (e.g. "collapse" in a text-LLM paper vs an image-diffusion paper).
Per SOP these get a resolve-first plan, not an experiment. None rose to a specified novel claim.

## Outcome: 0 new CPU-buildable articles (T0-T3) from the GPT-10 portfolio
Reasons are grounded in the engine's own output + cited quotes, not a surface guess:
correlational shells needing real systems, or restatements of published findings. A few could be
written only as T4/T5 (grounded cross-paper conjecture / convergent confirmation), which overlap
prior work and add little.

## The real, defensible deliverable (gate 6 — benchmark rows)
The honest contribution from this run is the ENGINE-EVALUATION data point (the GPT audit's main
recommendation; REALISTIC-PIPELINE step 6):

| run | topics | corpus | raw leads | testable | cleared Gate1+2+4 | parser | date |
|---|---|---|---|---|---|---|---|
| gpt10-frontier | 10 (hot AI) | 600 arXiv abstracts | 39 | 3 | 0 | en_core_web_lg | 2026-12-29 |

Interpretation: on 10 saturated/hot AI topics, the engine generates grounded candidates (39, each
cited) but prior-art + CPU-method-fit clears 0 for a novel simulatable article — consistent with
the branch audit and the assignment ("a topic may legitimately produce zero acceptable
hypotheses"). The engine's value here is measured generation + honest self-gating, not 10 articles.

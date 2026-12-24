# Curated-corpus grounding re-run — Discovery #8 (honest engine audit)

**Goal.** Earlier the Frontier scan failed its coverage gate (0.30) and returned 0 leads on a broad
arXiv query. We retried with a **hand-curated, verified corpus** of 20 real papers squarely on the
emergence / metric-mirage / scaling / phase-transition debate, to give the engine a fair chance to
contribute a lead.

## Curated corpus (20 papers, real abstracts fetched from arXiv, titles verified)
Wei *Emergent Abilities* (2206.07682) · Schaeffer *Mirage* (2304.15004) · Ganguli *Predictability and
Surprise* (2202.07785) · *BIG-bench* (2206.04615) · *Broken Neural Scaling Laws* (2210.14891) ·
*Chinchilla* (2203.15556) · Kaplan *Scaling Laws* (2001.08361) · Michaud *Quantization Model of Neural
Scaling* (2303.13506) · Lu *…just In-Context Learning?* (2309.01809) · Schaeffer *Predicting Downstream
Capabilities…* (2406.04391) · Du *…from the Loss Perspective* (2403.15796) · Hu *Infinite Resolution
Evaluation / PassUntil* (2310.03262) · Arora & Goyal *Theory for Emergence of Complex Skills*
(2307.15936) · Barak *Hidden Progress…SGD Learns Parities* (2207.08799) · Nanda *Progress measures for
grokking* (2301.05217) · *Inverse Scaling* (2306.09479) · *Inverse scaling can become U-shaped*
(2211.02011) · *Chain-of-Thought Prompting* (2201.11903) · *Sudden Drops in the Loss / phase
transitions* (2309.07311) · *Emergent Abilities: A Survey* (2503.05788).

## Result: coverage improved, but Frontier still surfaced 0 leads
| metric | broad arXiv (first try) | curated corpus |
|---|---|---|
| coverage gate (topic_document_share) | 0.30 (grade D) | **0.55 (grade D)** |
| topic-matched chunks | — | 17 / 20 |
| relation edges extracted | 129 (noisy) | **13** |
| topic-scoped edges | — | **2** |
| candidates generated | — | 1 |
| candidates passed | 0 | **0** |
| hypotheses returned | 0 | **0** |

The single candidate the engine formed was
*"emergent_abilities —increases→ rapid development of models"* (evidence: the Ganguli abstract), and the
engine's own **abductive filter correctly rejected it** as an `unrelated_bridge` — it is a downstream
consequence, not a scientific mechanism linking two concepts. No hypothesis survived.

## Honest diagnosis — why the engine doesn't lead on AI topics
The bottleneck is **relation extraction on machine-learning prose**, not the corpus. From 20 clean,
on-topic abstracts the extractor pulled only 13 typed relation edges and 2 scoped to the topic. The
engine's Frontier node bridges *typed subject–relation–object edges*; it does well on biomedical / crypto
corpora whose sentences are relational ("X inhibits Y", "A divides B"). ML abstracts instead report
*results and claims* ("accuracy improves smoothly with scale", "we show the metric causes the jump"),
which expose very few typed edges — so there is almost nothing for Frontier to combine.

## Takeaway (does not change the article)
- For AI topics the engine is a **grounding / coverage** tool, not a lead generator. Discoveries #6–#8
  came from the **reasoning + simulation** half of the pipeline; the engine grounded the terrain.
- This is stated plainly in the article Methods already ("engine grounded the terrain only"). The curated
  re-run **confirms** that with a clean corpus and quantifies the cause (sparse typed-edge extraction on
  ML prose), rather than leaving it as "the corpus was noisy."
- A better-suited engine mode for ML literature is **`Research <topic>`** (cited synthesis) rather than
  **Frontier** (typed-edge bridging). Frontier needs relational prose; ML writing rarely provides it.

## Follow-up: the engine's other modes were tested too (all honest refusals)
To be fair to the engine, we also ran its non-Frontier modes on the same curated corpus:
- **Research / document synthesis** (`"Write a detailed report about emergent abilities…"`): returned
  *"The retrieved passages do not settle that"* — 0 citations.
- **Direct grounded Q&A**, 4 questions including the literal title *"Are emergent abilities of large
  language models a mirage?"*: every one returned `insufficient_evidence`, 0 citations.

Retrieval works (17/20 chunks matched the topic), so this is the **answer layer declining to commit**,
not a retrieval miss. The engine is tuned to ground answers in the typed fact/relation representation it
extracts; ML-results prose yields little of that, so it **refuses rather than paraphrase** — the correct,
non-hallucinating behaviour, but it means this corpus produces no engine lead, synthesis, or cited
answer. The engine's demonstrated strength (ECDSA, biomedical corpora) is crisp relational/factual prose.
**Conclusion:** for the AI discoveries the engine is at most a coverage/terrain scaffold; the findings
come from the reasoning + simulation layer. Code: `research_synthesis.py`, `research_probe.py`.

## Files
- Corpus: `output/open_problems/frontier_emergent_abilities_curated/corpus.json` (20 real abstracts).
- Raw Frontier output: `output/open_problems/frontier_emergent_abilities_curated/frontier_raw.json`.
- Gate: `output/open_problems/frontier_emergent_abilities_curated/gate.json`.

All outputs UNVERIFIED_HYPOTHESIS; not a claim about any deployed model.

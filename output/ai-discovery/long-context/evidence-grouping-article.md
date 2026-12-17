# Can grouping supporting facts improve multi-hop answers at a fixed token budget?

**Amin Parva**

## Abstract

A model can miss a multi-hop answer even when all the evidence it needs is in the prompt. We used CPU-LLM to generate and review hypotheses about that gap, then tested whether putting supporting facts next to each other helps a model use them. In a 48-question HotpotQA pilot with labeled support, grouping raised answer F1 by 7.71 points while preserving the prompt's evidence and token budget. On 96 different questions, the estimated gain was 0.97 points and the confidence interval included zero. The follow-up also found no clear interaction with distractor difficulty.

**Generation disclosure.** CPU-LLM produced and reviewed the research leads from the literature and experiment summaries. Codex proposed the grouping comparison, implemented the experiments, and drafted this article from the recorded results.

## How we got from an open problem to a test

1. **Measure where the system falls short.** We started with a practical question about improving multi-hop answers under a fixed token budget. We measured evidence retention and answer quality separately. Question-aware selection retained all annotated support on ten more questions out of 96, while answer F1 barely moved. That gap gave us a more specific question about what the reader does with evidence it already has. [Selection benchmark](hotpotqa-selection-results.json)
2. **Feed the discrepancy back into CPU-LLM.** We added the measured result to the literature corpus and ran discovery again, focusing on why better evidence retention failed to improve answers. CPU-LLM surfaced the possibility that distractors and the reader’s ability to combine evidence were separate bottlenecks. Codex translated that lead into a comparison between adjacent and separated supporting facts. [Evidence added to the corpus](selection-evidence.json) · [Discovery receipt](selection-kb/context-discovery-synthesis-answer-gap.json)
3. **Change one part of the prompt at a time.** Using HotpotQA’s labels, we placed the same two supporting blocks together or apart within each distractor set. We matched token counts and balanced how often supporting evidence appeared in each slot. That gave us an estimate of the grouping benefit when the right evidence was already available. [Experiment code](benchmark_support_grouping.py) · [Pilot results](hotpotqa-support-grouping.json)
4. **Check prior work and refine the question.** We found a published precedent for varying the distance between labeled supporting documents. We fed the pilot and related work back into CPU-LLM, which surfaced a narrower question we could test with the same setup. Does the grouping benefit change when distractors have higher lexical relevance to the question? [Prior work](https://arxiv.org/abs/2412.10079) · [Discovery receipt](grouping-kb/context-discovery-synthesis-automatic-grouping.json)
5. **Repeat on fresh questions and update the conclusion.** The original interaction estimate was uncertain, so we reran the four conditions on 96 different questions. The follow-up failed to reproduce the pilot’s large grouping gain and left the interaction unresolved. The experiment also clarified what a practical solution still has to demonstrate. A system must identify which passages to group without dataset labels and show that its ordering improves answers under the same budget. [Follow-up results](hotpotqa-support-grouping-holdout.json)

## From evidence retention to evidence use

In an earlier fixed-budget benchmark, question-aware sentence selection increased the number of HotpotQA questions retaining all annotated support from 51 to 61 out of 96. Average answer F1 stayed about the same. We fed that result back into CPU-LLM. It surfaced a lead that hard distractors and the reader's ability to combine information could be separate constraints. We translated the lead into an experiment that varied adjacency while holding the evidence constant. [Earlier benchmark](hotpotqa-selection-results.json) · [CPU-LLM synthesis](selection-kb/context-discovery-synthesis-answer-gap.json)

## Pilot with labeled evidence

For each question, FLAN-T5 Small received two blocks containing the labeled supporting sentences and four distractor passages. We compared adjacent and separated support while balancing how often evidence occupied each slot. Grouping improved F1 under both sets of distractors. The pooled gain was **7.71 points**, with a paired bootstrap 95% interval of **3.17 to 12.71**. The comparison used dataset labels to identify support, so it tested whether the reader could benefit from adjacency when given the right evidence. [Pilot code](benchmark_support_grouping.py) · [Per-question pilot results](hotpotqa-support-grouping.json)

## A direct precedent

*Lost in the Middle, and In-Between* already varied the distance between known supporting documents on HotpotQA and other multi-hop benchmarks. It found that separating the evidence can lower answer accuracy. Our labeled-support result is a small CPU replication of that phenomenon, using sentence blocks and a position-balanced layout. The practical follow-up asks whether adjacency still helps when a simple ranker chooses the passages from the question alone. [Lost in the Middle, and In-Between](https://arxiv.org/abs/2412.10079)

Related work has also shown that distractor choice can change position sensitivity. In a NeoQA ablation, replacing same-timeline distractors with random-timeline distractors exposed a stronger beginning-to-end performance gap. Other work showed that plausible but incorrect reasoning chains can reduce multi-hop answer quality. The specific comparison here crosses grouping of labeled support with high- versus low-BM25 distractors on HotpotQA. [Weakest Link Effect, Appendix A.7.4](https://arxiv.org/html/2601.12499#A1.SS7.SSS4) · [Seemingly Plausible Distractors](https://aclanthology.org/2024.emnlp-main.147/)

## What CPU-LLM surfaced after the pilot

We added the labeled-support pilot, the selection results, and related literature to the knowledge base and reran discovery. CPU-LLM flagged a testable hypothesis that hard distractors and distance between supporting passages may interact. If their effects overlap, removing harder distractors and grouping evidence could yield a smaller combined gain than the sum of their separate gains. [Added evidence](grouping-evidence.json) · [CPU-LLM discovery receipt](grouping-kb/context-discovery-synthesis-automatic-grouping.json)

## Follow-up on 96 additional questions

We repeated the four-condition comparison with FLAN-T5 Small on a disjoint sample from the same HotpotQA validation split. We used the top and bottom four distractors by BM25 rank as proxies for harder and easier distractors, matched the token counts within each question, and averaged two layouts per condition. The interaction measures the grouping gain with higher-ranked distractors minus the gain with lower-ranked distractors. The pilot estimated a **+3.84-point** interaction in F1 (paired bootstrap 95% interval −3.93 to +11.96). The follow-up estimated **−0.75 points** (−6.76 to +5.17), with grouping gains of +0.60 points for higher-ranked distractors and +1.35 for lower-ranked distractors. The overall grouping gain was **+0.97 points** (−3.24 to +4.97). The follow-up provides neither clear evidence of the proposed interaction nor a replication of the pilot's large grouping gain. This comparison used one reader and labeled supporting sentences. [Follow-up results](hotpotqa-support-grouping-holdout.json)

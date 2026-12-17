# Replay timing in continual learning

## What the pilot measured

CPU-LLM surfaced two related leads about how replay affects adaptation to new data and retention of earlier tasks. We tested them on five sequential pairs of classes from the scikit-learn digits dataset, with a shared ten-class output head and ten matched seeds. The model took 80 updates per task with 48 examples per update. A 100-example reservoir supplied random replay. The four fixed mixes used zero, eight, sixteen, or twenty-four old examples per update after the first task. Fresh-start controls trained on the same incoming examples as the corresponding continual model. [Experiment](test_replay_mix.py) · [Per-seed results and learning curves](replay-mix-pilot.json)

- With zero, eight, sixteen, and twenty-four replay examples per update, mean old-task forgetting was **99.5, 48.3, 23.3, and 12.7 percentage points**, respectively. Final accuracy across all five tasks was **19.1%, 59.6%, 78.4%, and 85.5%**.
- At twenty-four replay examples, the continual model averaged **69.4%** current-task accuracy after ten updates. The fresh model trained on the same incoming examples averaged **83.6%**. At eight replay examples the corresponding figures were **86.5%** and **86.0%**. The eight-example continual model still trailed its fresh control on mean accuracy integrated over the full learning curve.

These results describe the tradeoff on one dataset, architecture, and task order. They do not establish an advantage for changing the replay ratio over time. The timing proposal was formulated after inspecting the pilot.

## Closest published work

- **Real-Time Balancing of Stability and Plasticity in Continual Learning** adjusts the number of replayed datapoints and the learning rate using feedback from stability and plasticity objectives. This is a direct precedent for feedback-controlled replay intensity in an adaptive speed-estimation application. [Primary study](https://pmc.ncbi.nlm.nih.gov/articles/PMC13459855/)
- **Learning to Replay** describes a meta-reinforcement learning approach that adjusts replay frequency and intensity according to estimated forgetting risk and task interference. This is direct precedent for learning when and how much to replay. [Primary study](https://www.sciencedirect.com/science/article/pii/S0031320326017097)
- **Adaptive Memory Replay for Continual Learning** dynamically changes the proportion of replay samples drawn from *each prior task* according to its susceptibility to forgetting. It addresses how to allocate replay among old tasks. [CVPR workshop paper](https://openaccess.thecvf.com/content/CVPR2024W/ELVM/papers/Smith_Adaptive_Memory_Replay_for_Continual_Learning_CVPRW_2024_paper.pdf)
- **Flashbacks to harmonize stability and plasticity in continual learning** uses a two-phase training process and reports gains on class- and task-incremental benchmarks. It gives a precedent for training phases with different roles. [Primary study record](https://pubmed.ncbi.nlm.nih.gov/40554297/)

Adaptive replay intensity and phased training both have published precedents. This search did not identify the exact proposed comparison of an increasing schedule, its reverse, and a fixed schedule with the same integrated replay count on this pilot. That is a replication and comparison question with unverified novelty.

## Budget-matched follow-up

This comparison has now been run with 20 matched seeds. The increasing schedule improved step-10 accuracy and reduced forgetting relative to the fixed schedule on this benchmark. The updated article reports the results and paired intervals. [Article](continual-learning-article.md) · [Timing results](replay-timing-pilot.json)

For each task after the first, compare **16 old examples per step throughout**, **8 then 24**, and **24 then 8**, switching halfway through the 80 updates. Every arm sees 1,280 replay examples and 2,560 new examples per task at a fixed batch size of 48. Hold the reservoir, architecture, update count, and evaluation checkpoints fixed. Run matched seeds across several task orders.

Measure mean current-task accuracy over the first 40 updates, old-task forgetting, and end-of-stream accuracy. An increasing schedule supports the proposed benefit if it improves early adaptation and stays within a predeclared forgetting tolerance relative to fixed replay. The reverse schedule tests whether timing matters independently of the total number of old and new examples. For a later feedback-controlled version, use held-out validation data to set the transition and enforce the same replay budget.

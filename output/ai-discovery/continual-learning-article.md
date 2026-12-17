# What CPU-LLM helped us test about forgetting in continual learning

**Amin Parva**

## Abstract

When a model learns a new task, replaying examples from earlier tasks can help it remember what it learned before. Every old example takes a place in the training batch that could have gone to a new one. We used CPU-LLM to turn that tradeoff into experiments. On a handwritten-digit benchmark, starting with less replay and increasing it halfway through each task improved both early adaptation and final accuracy compared with fixed replay at the same total budget.

**Generation disclosure.** CPU-LLM generated and reviewed research leads from the indexed literature. Codex drafted this article from the engine receipts and experiment JSON and implemented the training scripts and experimental controls.

## From research papers to experiments

We built a focused knowledge base from nine primary studies covering loss of plasticity, replay, gradient interference, parameter regularization, and network resets. Each entry is a summary linked to its source. CPU-LLM indexed 17 passages and gave the corpus an A on its knowledge-base quality check. That grade describes the indexed text and its suitability for the engine. [Corpus](continual-learning-corpus.json) · [Validation report](retention/ai-discovery-kb.json)

We asked how to reduce forgetting under a fixed replay budget and how to preserve the ability to learn new tasks. **Screened Frontier** combined relationships across papers and filtered generic candidates, returning four leads per question. The **Meta-Orchestrator** coordinated follow-up work. It scheduled two **Deepen** checks per question to examine the evidence for each link and invoked **Adaptive Discovery Bridge** to try a revised search after Frontier came up short. Separate **Discovery Synthesis** runs built on the candidate leads and returned 18 for retention and 22 for plasticity, including repeated and poorly formed candidates. These runs used the CPU engine without an external model provider. [Retention trace](retention/ai-discovery-research.json) · [Retention synthesis](retention/ai-discovery-synthesis.json) · [Plasticity synthesis](plasticity/ai-discovery-synthesis.json)

One Frontier lead predicted that interference-ranked replay and parameter regularization would provide overlapping benefits. Other leads pointed to the relationship between replay and new-task adaptation. Deepen identified evidence for individual mechanisms. We chose the experimental controls and wrote the training code to test what happened when those mechanisms were combined or varied.

## Experiment 1: Does ranked replay benefit from weight regularization?

Interference-ranked replay selects old examples whose loss is predicted to increase most after a virtual update on new examples. Elastic Weight Consolidation (EWC) penalizes movement in parameters estimated to be important to earlier tasks. Both methods have published precedents. We used a MIR-style ranking rule and a diagonal EWC penalty in a small shared-head classifier. [Interference-ranked replay](https://proceedings.neurips.cc/paper/2019/file/15825aee15eb335cc13f9b559f166ee8-Paper.pdf) · [Elastic Weight Consolidation](https://doi.org/10.1073/pnas.1611835114)

We trained on five consecutive pairs of classes from scikit-learn’s handwritten digits dataset. Across four conditions, we matched ten random seeds, the task order, a 100-example buffer, and 16 replay examples per update after the first task. We measured forgetting as the mean drop from each earlier task’s best recorded post-task accuracy to its accuracy at the end of training.

At the weaker EWC setting, mean forgetting was **10.50 percentage points** with random replay, **8.31** with ranked replay, **11.24** with random replay plus EWC, and **8.47** with ranked replay plus EWC. Ranked replay alone also had the highest final accuracy, **90.23%**. Its mean CPU runtime was higher than random replay’s because ranking scored a candidate pool before selecting replay examples. [Experiment code](test_replay_regularization.py) · [Weaker EWC results](replay-regularization-sensitivity.json)

The paired interaction on forgetting was **−0.57 percentage points** at the weaker setting. A positive value would have indicated that the combined reduction fell short of the sum of the individual reductions. The stronger EWC setting also gave a negative interaction, with much of its magnitude driven by one seed. EWC failed to improve the random-replay baseline at either setting. The experiment therefore leaves open whether the two methods overlap in a regime where each is independently effective. [Stronger EWC results](replay-regularization-pilot.json)

## Experiment 2: How does the replay mix affect learning speed?

We kept the training batch at **48 examples**, varied the number drawn from the reservoir, and measured accuracy throughout each new task. For every replay mix, we also trained a fresh-start model on the same incoming examples, in the same order, without replay. This allowed us to compare adaptation at the same exposure to current-task data. The continual and fresh models differed in both training history and the presence of replay, so the gap measures their combined effect under this setup. [Experiment code](test_replay_mix.py)

- **0 replay examples per update:** 99.5 points of forgetting and 19.1% final accuracy across all five tasks.
- **8 replay examples:** 48.3 points of forgetting and 59.6% final accuracy.
- **16 replay examples:** 23.3 points of forgetting and 78.4% final accuracy.
- **24 replay examples:** 12.7 points of forgetting and 85.5% final accuracy.

The tradeoff appeared early. With 24 replay examples, current-task accuracy after ten updates averaged **69.4%** for the continual model and **83.6%** for its matched fresh-start control. With eight replay examples, the continual model was slightly ahead at that checkpoint, **86.5% versus 86.0%**, and slightly behind over the full learning curve. [Per-seed results and learning curves](replay-mix-pilot.json)

## Experiment 3: Does the timing of replay matter at a fixed budget?

The pilot suggested a direct test: give a model more room to learn the new task early, then replay more old examples later. Feedback-controlled replay and phased training already have published precedents. Prior work has adjusted replay intensity in response to stability and plasticity, learned replay timing from forgetting and interference, and changed how replay is distributed among earlier tasks. [Feedback-controlled replay](https://pmc.ncbi.nlm.nih.gov/articles/PMC13459855/) · [Learning to Replay](https://www.sciencedirect.com/science/article/pii/S0031320326017097) · [Adaptive Memory Replay](https://openaccess.thecvf.com/content/CVPR2024W/ELVM/papers/Smith_Adaptive_Memory_Replay_for_Continual_Learning_CVPRW_2024_paper.pdf) · [Flashbacks](https://pubmed.ncbi.nlm.nih.gov/40554297/)

We compared **16 old examples per update throughout**, **8 then 24**, and **24 then 8**, with the switch halfway through each 80-update task. Each condition used 1,280 old examples and 2,560 new examples per task after the first, with the same 100-example reservoir and 48-example batch size. The comparison used 20 matched seeds, the same class order, and the same train/test split as the fixed-mix pilot. [Experiment code](test_replay_mix.py) · [Timing results](replay-timing-pilot.json)

- **Fixed 16:** 82.47% new-task accuracy at step 10, 23.65 points of old-task forgetting, and 78.24% final accuracy.
- **8 → 24:** 86.43% new-task accuracy at step 10, 15.20 points of forgetting, and 84.34% final accuracy.
- **24 → 8:** 70.18% new-task accuracy at step 10, 41.25 points of forgetting, and 64.75% final accuracy.

Compared with fixed replay, **8 → 24 improved step-10 accuracy by 3.96 percentage points** (paired bootstrap 95% interval **2.48 to 5.59**), **reduced forgetting by 8.45 points** (**7.69 to 9.24**), and **improved final accuracy by 6.10 points** (**5.48 to 6.74**). Mean new-task learning-curve area, normalized to the 80-update window, also improved by **2.89 points**. The intervals reflect variation across seeds on this fixed split and task order.

This was an exploratory follow-up motivated by the earlier pilot. Repeating the comparison on independent splits, different task orders, and larger benchmarks would establish where the schedule generalizes. [Prior-art and experiment note](replay-mix-findings.md)

## What this case study shows

CPU-LLM helped us select a question and connect it to evidence we could inspect. The first experiment did not support the predicted replay–regularization interaction. The timing experiment showed that the order of replay mattered even with the same total budget. The result is specific to this benchmark, model, and task order, and gives a concrete schedule to compare in a broader replication.

To reproduce the timing run from this directory with PyTorch, NumPy, and scikit-learn installed:

```shell
python test_replay_mix.py --timing --seeds 20 --output reproduced-timing.json
```

# Discovery #6 (hot AI topic) — SCAN: does RL expand reasoning beyond the base model, or only sharpen it?

**Status: grounding step.** UNVERIFIED_HYPOTHESIS. Not a claim about any specific deployed model.

## The open question (hot, contested, 2025–26)
Reasoning LLMs trained with reinforcement learning from verifiable rewards (RLVR / RLHF) post large
gains on math/code benchmarks. But *what* does RL actually do?
- **Sharpening camp** (e.g. Yue et al., "Does RL Really Incentivize Reasoning Capacity Beyond the
  Base Model?"): RL raises single-sample accuracy (pass@1) but the **base model matches or exceeds the
  RL model at high pass@k** — i.e. RL re-weights sampling toward solutions the base could already
  find, and *reduces output diversity*. No genuinely new capability; the pass@k curves **cross**.
- **Expansion camp** (ProRL / prolonged-RL, curriculum/exploration RL): with enough or better-explored
  RL, models solve problems the base **never** solves at any k — a real outward move of the
  "reasoning boundary"; **no crossover**.

Both are published with real numbers. The sharp question:

> Is the RL gain **sharpening** (concentration on the base model's already-reachable solutions, with a
> diversity cost that shows up at high k) or **expansion** (new problems reachable that had zero base
> probability)? Is the pass@k **crossover** the diagnostic that separates them — and can the two camps
> be reconciled as two regimes of a single governing variable (exploration reach outside base support)?

## Engine grounding (CPU-LLM Frontier)
arXiv scan, 150 abstracts, topic `rl_reasoning` (tag rlboundary). Coverage gate **FAIL (grade D,
topic-share 0.59, 315 relations)** across three query tightenings — the arXiv RL×LLM literature is
genuinely heterogeneous, so ~0.59 on-topic is the ceiling; ran Frontier with `--force`. The engine is a
contributor, not an authority; the grounding is broad and the specific framing is the author's. Despite
the starved corpus, Frontier returned **22 hypotheses that independently surface both sides**:

- **Expansion:** "Deep networks may **increase** reasoning capabilities of LLMs through RL" (#3);
  "**Prolonged** Reinforcement Learning and PSN-GRPO may jointly drive **Reasoning Boundaries**" (#8).
- **Sharpening / diversity loss:** "Deep networks may **reduce diversity** of reasoning behaviors
  through RL" (#4); "corrections may **reduce Reasoning Boundary** through RLVR" (#12).
- **pass@k & the boundary:** "**pass@256** scores and reasoning boundaries may move together ...
  boundary-aware Curriculum RL" (#10); "escaping **entropy collapse** increases reasoning
  performance" (#11).

Leads #3 and #4 together ARE the crux (RL increases capability *and* reduces diversity), with the exact
vocabulary — reasoning boundary, pass@256, entropy collapse — of the live debate.

## Sharp, simulable question (PROTOTYPE next)
Model the base model as a latent per-problem success probability p_i. pass@k = mean_i[1−(1−p_i)^k].
RL acts via two composable operators with one knob each:
- **Sharpening ρ:** raise p_i on reachable problems (p_i>0), but with correlated/less-diverse sampling
  so effective coverage at high k saturates (diversity cost).
- **Expansion ε:** move a fraction of unreachable problems (p_i=0) to p_i>0.

Predictions to test: (1) pure sharpening → RL wins at low k, **base crosses RL at high k** (Yue);
(2) any expansion ε>0 → RL dominates at all k, **crossover disappears** (ProRL); (3) the **crossover
point k\*** and a **coverage-vs-concentration decomposition** of the pass@k gap separate real capability
expansion from a low-k sampling illusion — reconciling the camps by one governing variable (exploration
reach outside base support).

## Files
- Grounding: `output/open_problems/frontier_rl_reasoning_rlboundary/` (corpus, frontier_raw, gate).
- Sim/analysis/figure + article: to follow.

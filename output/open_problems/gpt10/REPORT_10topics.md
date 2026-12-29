# GPT-10 AI Topics — Discovery Triage Report

Date: 2026-12-29. Method: CPU-LLM evidence engine + reasoning + CPU simulation.
Standing rule: a lead is a hypothesis that (a) reduces to a CPU simulation we can run **to
closure** and (b) survives a prior-art gate. Tier vocabulary: T0 discovery · T1 reproduction/
boundary · T2 diagnostic/method · T3 scoped prototype · T4 hypothesis+plan · T5 convergent.

## How to read "leads"
A **lead** = a surviving, buildable hypothesis after Gate 1. "Residue" = the narrow open slot
left after the core claim is found convergent. Only 3 of 10 topics were taken to a full prior-art
gate; the other 7 were screened out at **Stage 0 (method-fit)** because their core question needs
LLM/GPU/real-system scale we cannot close on CPU — those are "not gated", not "disproven".

## Master table

| # | Topic | Area | CPU fit | Stage reached | Leads | Tier ceiling | Closest prior art | Verdict |
|---|-------|------|---------|---------------|-------|--------------|-------------------|---------|
| 1 | Long-horizon agent reliability | hot | STRONG | Gate 1 | **0** | T5 | 2611.13254 Dependable Long-Horizon LLM Agents; 2604.11978 Horizon; classical reliability theory | Decline — convergent both sides; open residue needs real trajectory data |
| 2 | Agent security / provenance | hot | WEAK | Stage 0 | 0 | — | Securing Agentic Reasoning survey 2026 | Not gated — core needs real indirect-injection on real agents/tools |
| 3 | Real-world eval beyond benchmarks | hot | WEAK | Stage 0 | 0 | — | Princeton Emerging Trends 2026; 2605.20520 | Not gated — meta-measurement, needs real agents |
| 4 | Causal / temporal memory | hot | MEDIUM | Stage 0 | 0 | T3? | 2603.07670; 2608.15008 memory evals | Not gated — H reducible to toy retrieval but "causal>similarity" likely known; low priority |
| 5 | World models: causal vs plausible | hot | MEDIUM | Stage 0 | 0 | T3? | State of World Models 2026; model-based RL canon | Not gated — toy gridworld simulatable but heavily trodden |
| 6 | Adaptive inference-time compute | hot | WEAK-MED | Stage 0 | 0 | — | Test-time-scaling survey IJCAI 2026; 2507.02076 | Not gated — real claim lives on reasoning LLMs |
| 7 | Mech-interp causal validation | hot | STRONG | Gate 1 | **1** | **T2** | CIF 2607.08349; 2407.08734; 2605.08012 | **SURVIVOR** — validator false-positive-rate benchmark on toy net w/ known circuit (CIF answers a different question) |
| 8 | Synthetic data / rare-event collapse | hot | STRONG | Gate 1 | **0** | T2 | 2611.30897 Rare-Mode Collapse; Shumailov Nature 2024; Dohmatob ICML 2024 | Decline — core textbook; lead-time residue already mapped by 2611.30897 |
| 9 | Clinical AI agents | hot | WEAK | Stage 0 | 0 | — | Medical AI Agents scoping review 2026 | Not gated — needs real clinical data/agents; safety-restricted |
| 10 | Energy per verified task | hot | WEAK | Stage 0 | 0 | — | Joule 2026 inference-energy; TokenPowerBench | Not gated — hardware/systems profiling, not a CPU closure |

## Tally
- Topics taken to full prior-art Gate 1: **3** (Topics 1, 7, 8).
- Surviving buildable leads: **1** (Topic 7 — T2 methodological diagnostic).
- Declined at gate: **2** (Topics 1, 8).
- Screened out at Stage-0 method-fit (need LLM/GPU/real systems): **7** (Topics 2,3,4,5,6,9,10).
- Discoveries (T0): **0**. T1: 0. T2 leads: 1.
- CPU-simulatable-to-closure topics: **4** (1,7,8 strong; 5 medium).

## The one surviving lead (Topic 7)
**Claim:** a *controlled false-positive-rate benchmark* for mechanistic-interpretability circuit
validators. On a small net with a KNOWN ground-truth circuit (reuse our modular-arithmetic /
grokking infra), inject deliberately-spurious-but-plausible "circuits" and measure how often each
validator (activation patching, faithfulness-% threshold, causal scrubbing) **wrongly passes**
them; test whether requiring behavioral AND activation agreement lowers the FPR.
- **Why it survives:** CIF (2607.08349) certifies the *statistical stability* of a fidelity
  estimate; it does not measure the rate at which a causally-wrong circuit is accepted. That slot
  is unfilled (both prior-art searches said so explicitly).
- **Honest ceiling:** T2 (method diagnostic), not a discovery. Moderate convergent-risk. Fully
  CPU-simulatable.

## Useful context beyond the 10
- Separately, the pre-GPT-10 empirical-shaped scan produced a second live T2: the **SAE
  optimization-path residue** (does a trained SAE sit in the "diffuse phase" while the exact
  objective's near-global minimizer merges?). Also hot-area, also T2. See
  `output/open_problems/_topic_scan/SCAN_empirical_shaped.md`.
- Evidence effort this round: ~8 web prior-art searches (2 per gated topic + 2 competitor
  abstract reads), full gate records in `output/open_problems/gpt10/GATE1_topic0{1,7,8}_*.md`.

## Honest meta-finding
A list of *high-interest* AI areas is, by construction, a list of *hot, already-worked* areas.
Every one of the 10 has an established core; the only survivors are narrow T2 method residues,
each with a named 2026 competitor to position against. This matches the branch-audit lesson and
the assignment's own stance ("a topic may legitimately produce zero acceptable hypotheses… the
desired outcome is not ten articles"). Realistic article yield from this portfolio: **one honest
T2** (Topic 7), optionally a second (SAE residue) — zero discoveries.

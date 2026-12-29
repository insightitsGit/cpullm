# GPT-10 Topic 1 — Long-horizon agent reliability — GATE 1 (prior-art): DECLINE

**Sharp hypothesis tested at gate:** an unresolved-dependency-structure metric predicts terminal
failure of a multi-stage agent pipeline better than step count (length), at matched length.

## Prior-art search (date 2026-12-29)
Two angles — the AI-agent framing and the underlying reliability theory.

**AI-agent side (hot, 2026 cluster — claim already reported):**
- arXiv:2604.11978 "The Long-Horizon Task Mirage? Diagnosing Where and Why Agentic Systems
  Break" — HORIZON benchmark, 3,100+ trajectories; breakdown is a *shift in failure composition*
  as horizon grows, not just a success-rate drop.
- arXiv:2611.13254 "Dependable Long-Horizon LLM Agents" — explicitly argues long-horizon
  failure claims should **name the dependency structure and horizon component that changed**;
  models cascading as one error influencing many later steps. ~= our hypothesis, stated.
- arXiv:2509.25370 "Where LLM Agents Fail and How They Can Learn From Failures" — root-cause
  error propagation; *early mistakes dominate*, especially on long tasks.
- arXiv:2605.30434 LongDS-Bench — failures dominated by cascading + state-management errors;
  dependency structure a separate bottleneck.

**Reliability-theory side (mature — mechanism is textbook):**
- Series-parallel systems with cascading failures (recursive aggregation via extended
  reliability block diagrams; models cascade probabilities, not path length alone).
- Interdependent-network cascades (severity depends on dependency-link structure, not length;
  topology-only measures mislead when redundancy exists).
- Reliability block diagrams / series-parallel baseline: series fails on any component.

## Verdict: CONVERGENT / ALREADY-ESTABLISHED -> DECLINE at Gate 1
A CPU DAG/Markov simulation would re-derive classical reliability theory and *illustrate* what
the 2026 agent-failure papers already report empirically. Honest ceiling = T5 (convergent
confirmation), no novel mechanism.

**Genuinely-open residue is NOT CPU-closure-able:** no paper yet fits a *head-to-head
predictive comparison* (dependency metric vs length) on agent trajectories — but adjudicating
that for real agents needs real trajectory data (which the 2026 papers hold and we do not). Our
toy sim cannot settle it; reliability theory already guarantees the toy-model answer.

Decision: decline. Proceed to Topic 7.

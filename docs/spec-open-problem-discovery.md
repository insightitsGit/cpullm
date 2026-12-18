# Spec — open-problem discovery with CPU-LLM (consumption layer)

## 1. What we are doing
Drive CPU-LLM to produce **novel yet honest leads** on open problems, and **verify every lead with
an independent checker that does not use the engine**. The engine proposes; an external oracle
disposes. This is deliberately domain-general: ECDSA is the first instance, not the point.

Two objects run in parallel:
- **A — leads:** generate grounded, specific, testable candidate relations on an open problem.
- **B — method:** a repeatable consumption/best-practice path (see the playbook).

## 2. Non-negotiables (honesty contract)
- CPU-LLM is an **evidence engine, not a generator**. It proposes cited, clearly-`UNVERIFIED`
  hypotheses; nothing is promoted to fact without a deterministic check.
- **Independent verification.** A lead is never certified by the same engine that produced it.
  Verification is a separate program (`independent_verify.py`) that **imports no `cpu_llm` code**,
  re-derives the check from first principles, and can only return `verified / refuted /
  not_checkable`. This is essential precisely *because* we might generate something novel — a
  novel claim self-certified by its author is worthless.
- We do **not** claim to have solved any open problem. We claim, at most, that specific *instances*
  of a generated statement were independently checked over a stated range, and we say exactly what
  range.
- "Novelty" = valid, less-trodden, testable — screened and (instance-)verified — never
  "unprecedented proof".

## 3. The consumption data flow (from docs/consumption-dataflow-design.md)
```
frame → breadth retrieve (dense ∪ typed foundation edges ∪ recursive) → multi-generator
      → 18-node panel (condition binding) → novelty-aware re-rank → VERIFY (independent) → report
```
Driver: `tools/research/orchestrate_discovery.py` (composes existing engine routes, no engine edits).
Independent oracle: `tools/research/open_problems/independent_verify.py` (no engine import).

## 4. Independent verification protocol
1. The orchestrator emits leads (subject, relation, object, text, lead_status, routes, novelty).
2. `independent_verify.py` reads those leads and, for each, tries to extract a **computationally
   decidable instance claim** (e.g. "every even n in [4,N] is a sum of two primes").
3. It checks that claim from scratch (its own primality / iteration / arithmetic), over an explicit
   bound, and records `verified | refuted | not_checkable`, the method, the bound, and a witness
   (a counterexample if refuted, or the range covered if verified).
4. Only `verified` (with its bound) is reported as checked; everything else stays a candidate.
5. The engine's own math node may *also* run, but its verdict is advisory and never substitutes for
   the independent oracle. On disagreement, the independent oracle wins and the gap is reported.

## 5. Evaluating the consumption layer (what we measure, per problem)
- **Discrimination:** did verifiable/specific leads rise above generic recombinations? (# dropped
  generic; rank of the first independently-verifiable lead.)
- **Grounding:** fraction of top-k leads carrying premises/citations.
- **Independent outcome:** of the checkable leads, how many `verified` vs `refuted` vs
  `not_checkable`, and over what bound.
- **Honesty:** every surviving claim labelled `UNVERIFIED` unless the independent oracle verified an
  instance; no conjecture asserted as proved.

## 6. Problem set (this round)
| problem | status | independent instance-check |
|---|---|---|
| ECDSA key recovery | solved attacks, used as ground truth | HNP harness / nonce-reuse linear solve (deterministic, `d·G==Q`) |
| Collatz 3n+1 | **open** | iterate each n to 1 under a step cap; check stopping-time / parity sub-claims |
| Goldbach (strong) | **open** | sieve primes, check every even n in [4,N] is p+q |

ECDSA leads must verify (ground truth — a sanity check on the pipeline). Collatz/Goldbach leads are
checked per-instance over an explicit bound; a `refuted` lead is a *useful* result (the pipeline
caught a false generated claim), a `verified` instance is **not** a proof of the conjecture.

## 7. Adding a new open problem
1. Curate a small, accurate fact corpus (`output/open_problems/<name>/sources.json`) and ingest it.
2. Extend the foundation with that domain's typed concepts/edges if disambiguation is needed.
3. Register an independent checker in `independent_verify.py` (its own math, no engine import).
4. Run `orchestrate_discovery.py`, then `independent_verify.py`; record the evaluation above.

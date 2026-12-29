# SUN-assisted routing benchmark protocol

Status: protocol proposal; no routing-accuracy results are claimed by this document.
Branch: `research/sun-main-integration`

## Purpose

Measure whether SUN improves the interpretation of a request and the selection of existing CPULLM capabilities, compared with the current classifier/router. Keep this evaluation separate from the existing SUN proof-competition benchmark.

The existing `benchmarks/sun-main-v1` competition measures bounded proof/decision behavior of Main versus SUN. It does not measure prompt-to-node routing. Its scores must not be presented as classifier-routing results.

## Arms

- **A: Current route.** Existing request planner, trigger functions, specialist classifier, and flag contract. This is the baseline.
- **B: SUN semantic interpretation.** SUN produces the typed semantic request representation, without changing node selection.
- **C: SUN-assisted route (offline simulation).** A deterministic, versioned mapping translates only eligible SUN semantic intents into existing registered capability candidates. The current flag contract is then applied in simulation. No live node is activated by this arm.

A later opt-in execution arm may be added only after the offline results and safety review pass.

## Dataset design

Freeze a versioned corpus with independent expected capability labels and per-task annotations. Include:

1. Clear single-intent requests.
2. Compound requests with two or more tasks and explicit dependencies.
3. Negated instructions and requests that mention a capability without asking to execute it.
4. Quoted/fenced examples containing trigger words.
5. Ambiguous references and underspecified requests.
6. Conditional, exception, modality, quantifier, passive-role, and temporal-scope cases.
7. Explicit caller-option cases, kept separate from prompt-only classification.
8. Guarded, strict-evidence, and access-limited cases to verify no policy bypass.

Split by template/topic/source family into development and held-out sets. Do not split near-duplicate paraphrases across train/development and held-out sets. Freeze labels and corpus hashes before running the final comparison. Use at least two annotators for the held-out set and adjudicate disagreements.

## Metrics

Report per capability and macro/micro aggregates:

- Precision, recall, and F1 for requested capability detection.
- False activation rate and missed activation rate.
- Exact task decomposition and dependency accuracy.
- Negation/quotation/ambiguity handling accuracy.
- Unauthorized activation count (must be zero).
- Canonical execution-order violations (must be zero).
- Agreement between simulated requested flags and actual execution traces where execution is permitted.
- Repeat mismatch rate.
- Median and p95 latency; peak memory/CPU where available.

Report raw counts and confidence intervals alongside percentages. Keep abstentions and ambiguous cases visible rather than silently dropping them.

## Analysis

- Compare A vs C on the same frozen inputs.
- Report B's semantic interpretation quality separately from routing quality.
- Break down results by capability and linguistic phenomenon.
- Audit every false activation and missed activation.
- Compare actual `routing.executed_nodes` against the plan on an explicitly permitted end-to-end subset.
- Confirm all policy-protected cases remain blocked/held as expected.
- Do not use proof-competition scores as a substitute for routing scores.

## Run and artifacts

The final harness should write:
- `results.json`: per-case input ID, gold labels, arm outputs, mapping decisions, trace, timing, and error category;
- `summary.md`: metrics and limitations;
- `manifest.json`: corpus version/hash, code revision, environment, flags, and run metadata.

Keep raw prompts and source text out of public CI artifacts unless the corpus is explicitly approved for publication. Store case IDs and minimized diagnostics where possible.

## Merge gate

Do not merge to `main` on a single aggregate accuracy number. Require:
- all existing regression and safety suites pass;
- zero unauthorized activations and zero execution-order violations;
- no evidence-integrity or proof-soundness regression;
- statistically and practically meaningful improvement on held-out routing metrics, or a documented reason to keep SUN shadow-only;
- acceptable latency/resource overhead;
- review of every material error category and a reproducible CI artifact.


## Executable pilot status

The directory now includes a provisional corpus, manifest, and offline runner:

- `corpus.jsonl`: 70 pilot cases spanning single intent, negation, quotation,
  conditionals, modality, temporal scope, compound requests, ambiguity, API
  options, and policy-oriented examples.
- `manifest.json`: records the corpus status and annotation limitations.
- `run_benchmark.py`: runs three pilot arms and writes per-case results.

The current pilot is intentionally **not** a final comparison. Arm A calls the
existing `cpu_llm.compound.intent.decompose` classifier and maps its intents to
capabilities. Arm B is a small regex-based semantic prototype, not the
production SUN compiler. Arm C maps those prototype intents to capability
proposals without executing graph nodes. The pilot labels are provisional and
single-authored. Therefore, its scores are diagnostic only and must not be used
to claim SUN superiority.

Run from the repository root:

```bash
python benchmarks/sun-routing-v1/run_benchmark.py
```

The next step is to validate the harness against the repository's actual
environment, audit every label and baseline mapping, expand the corpus to at
least 200 cases, and independently double-annotate the held-out split before
treating any result as an acceptance metric.

# SUN end-to-end stage diagnostics v0.1

Objective: locate the first observed blocker for the six archived 18/24 misses
(dev-4, dev-28, dev-119, dev-33, dev-216, dev-86), with the other 18 as replay
controls. Compare three different observations without conflating them:
archived reviewed-policy decisions (18/24), ordinary live API baseline/shadow
preservation, and independent native provider admission on the same scoped data.

## Request-local tracing

`CPU_LLM_SUN_TRACE=1` is opt-in in addition to SUN eligibility and flags; default
is off. `semantic_diagnostics.py` emits bounded ordered stage events with elapsed
milliseconds and authorized source ids/hashes. No raw text or queries in the new
stage events, no global logger, no new model, no external sink, no full corpus
reads, no change to legacy answers or proof admission. The existing shadow
receipt holds full typed graph, binding, hop and node receipts. Trace source ids
and hashes are validated at the same shadow boundary; per-query counts retain
hits that fusion discarded but their ids are omitted from the emitted receipt.
The existing hop trace records proof-check invocation or its skip reason for
 each round; the existing dynamic chain records actual goal rejection reasons.
Timing is observational and does not establish a performance SLA.

Stages: scenario admission, query graph, scoped retrieval variants, retrieval
fusion, hydrated source graphs with per-document parser rejections, root
alignment, condition binder, compiler gate, logical admission, hop summary,
verification. Unexecuted stages remain absent or explicitly not invoked; never
infer a downstream proof error if no usable goal reached it.

## Native benchmark

The existing paired 24-case workflow runs the original API with SUN off/on,
then the independent provider, preserving all response contracts. For each frozen
case, save `stage-traces.jsonl` with original public fixture question/scenario,
archived reviewed decision/reply, live native contracts/routing/gates, and full
validated independent shadow receipt. Save `stage-summary.json` with the first
observed blocker, assumption and source rejection counts, actual hop searches,
chain rejections and proof checks. Print `SUN_TRACE_CASE` and `SUN_TRACE_SUMMARY`
for direct CI log review. Artifacts are benchmark-only; do not enable general
persistent logging of tenant content. The compact first-blocker classifier is a
diagnostic heuristic; inspect full receipts for downstream issues. Assertions
require the same 24 IDs, six historical misses, final stage telemetry and original
contracts; controls must retain original verified proof and RCE checks.

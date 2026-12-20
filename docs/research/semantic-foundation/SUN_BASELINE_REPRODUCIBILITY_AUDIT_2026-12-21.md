# Baseline reproducibility and activation audit — 2026-12-21

## Finding and scope

Historical 18/24 (75%) is the recorded first-turn score of an audited
reviewed-policy workflow, not an automatic raw-language API benchmark.
The current paired native probe reports 0/24 in both arms. This establishes
neither regression nor preservation of historical accuracy. Freeze further
feature expansion until measurement and original engine coverage are restored.

Reference: docs/conditionalqa-frozen-24-replay-spec.md, tracked
output/ai-discovery/policy-revisions/policy-24-expanded-partial-rerun.json,
evaluate_reviewed_policies.py, replay-policy-conceptual-frontier.py,
probe-foundation-24.py and probe-semantic-understanding-node.py.

The reviewed evaluator constructs a PolicyRule from the reviewed predicate,
binds explicit reviewed facts and unknown values, enumerates assignments
through PrismThinker's PolicyEvaluator and verifies exact scoped source
quotes before execution. The historical replay uses an adapter and staged
recovery, including reviewed claim plans for three misses. It is not an
unassisted app.ask call. The exact 18 old matches are frozen, not a fresh
execution result.

Required archived inputs absent from the checked research and
codex/travel-research-handoff branches:
- reviewed-policy-fixtures.json
- policy-24-fresh-regression.json
- native-policy-probe-results.json
- frozen PostgreSQL/pgvector benchmark snapshot and its configuration

The original 24 question IDs, expected labels, recorded decisions, replies
and recovery traces are tracked. The original dev.json and documents.json
can be fetched with pinned Git blob checksums by the native probe.
Do not substitute historical labels or responses for reviewed predicates,
facts or evidence. Do not fabricate receipts or silently change protocol.

## CI evidence

Run 40 (50674850439), commit edadbb338cdcd2bdeea907c5f3981f4ebc3ded42:
24 paired response contracts unchanged, baseline_exact=0, node_exact=0;
15 clarification/protected status, 9 partial/existing-receipt-or-compound,
zero runtime specialist admissions. Independent provider: 23 unresolved
goals, one compiled goal, zero verified proofs; 232 newly found sources
across 24 cases, zero verified hop decisions. Original controlled condition
replay 26/26 expected outcomes (11 verified); compiler 16/16 expected
outcomes (7 verified); native compiler controls 27 passed. A passing workflow
does not certify real-case correctness.

Run 41 (50675742034), commit c061f46baa6d82cb17acd676fd4221b480558617:
regression job passed; native compiler control failed on request-local
recipient binding ("I intend to send her the parcel."). No 24-case replay
was executed. Treat this as a separate open implementation defect.

## Approved recovery sequence

1. Locate and recover original reviewed fixtures, retrieval snapshot and
   reproducible index/configuration. Check integrity, provenance, case IDs
   and source scopes; record missing inputs explicitly.
2. Re-execute reviewed path with original evaluator, source binding,
   snapshot, staged recovery, approved plans and no generative fallback.
   Require 18/24 or more AND no regression of any original 18 matches.
   A saved-receipt audit is not this gate.
3. Bridge the new semantic blueprint as an opt-in advisory input to the
   existing reviewed policy/claim path, never as a replacement rule,
   permission or fact. Prove scoped source replay and flag-off equivalence.
   Keep the actual runtime eligibility gate intact unless separately
   designed and approved.
4. Record retrieval coverage, compilation/assumption coverage, source-rule
   replay, node activation, verified proofs, response decisions and timings
   as separate metrics. Distinguish unresolved from wrong decisions.
5. Enforce the original per-case regression gate on identical reviewed
   inputs before feature acceptance; keep raw-language shadow metrics in
   a separate scoreboard. Missing inputs must be an explicit blocked
   status, not pass, 0/24 or successful 18/24 reproduction.

Six historical misses: dev-4, dev-28, dev-119, dev-33, dev-216, dev-86.
No change to original engine, tenant scope, source approval or promotion
rules in this audit.

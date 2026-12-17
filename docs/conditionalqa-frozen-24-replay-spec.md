# Frozen 24-case ConditionalQA replay specification

## Purpose

This development test measures whether CPU-LLM can apply archived policy guidance to a scenario with source evidence. The cases cover applicability, exceptions, incomplete policy coverage, and facts a user must confirm. The frozen selection contains 24 questions across 17 policy documents. The recorded baseline is **18/24 exact first-turn labels**. The set has informed development and should be used to detect regressions. Use independently selected policies for a generalization test. [Case study and original questions](articles/how-can-ai-apply-policy-without-guessing.md#appendix-a-all-24-frozen-questions-and-recorded-replies)

## Audit the frozen run from a Git checkout

The tracked replay contains the original labels, decisions, replies and per-case recovery stages. Run this from the repository root with Python 3.11 or newer. This audit scores saved decisions and needs no database, model, or API credentials.

~~~powershell
@'
import json
import re
from pathlib import Path

root = Path("output/ai-discovery/policy-revisions")
record = json.loads((root / "policy-24-expanded-partial-rerun.json").read_text(encoding="utf-8"))
cases = record["cases"]
article = Path("docs/articles/how-can-ai-apply-policy-without-guessing.md").read_text(encoding="utf-8")
frozen_ids = re.findall(r"^### A\d+\. (dev-\d+)$", article, flags=re.MULTILINE)
assert len(frozen_ids) == len(set(frozen_ids)) == len(cases) == 24
assert [case["id"] for case in cases] == frozen_ids
misses = [case["id"] for case in cases if case["expected"] != case["full_decision"]]
assert misses == ["dev-4", "dev-28", "dev-119", "dev-33", "dev-216", "dev-86"]
assert len(cases) - len(misses) == record["summary"]["full_label_matches"] == 18
print(f"Exact first-turn matches: {24 - len(misses)}/24")
for case in cases:
    print(case["id"], case["expected"], case["full_decision"], case["status"])
'@ | python -
~~~

[Tracked replay with expanded partial recovery](../output/ai-discovery/policy-revisions/policy-24-expanded-partial-rerun.json) · [Earlier staged replay](../output/ai-discovery/policy-revisions/policy-24-staged-with-claim-plans.json)

## Execute a fresh CPU-LLM replay

The live runner and its benchmark inputs are under `output/ai-discovery/policy-revisions/`. The travel handoff branch includes the runner, helpers, and recorded replies. The audit above runs from a clean checkout. To reproduce the same live workflow, first obtain the archived inputs below and a copy of the frozen PostgreSQL/pgvector benchmark index. The runner is `replay-policy-conceptual-frontier.py` and imports helpers from that directory, including `compare_retrieval_prompts.py`, `benchmark_weighted_links.py`, `evaluate_reviewed_policies.py`, and `run_conditionalqa.py`. It reads:

- `conditionalqa-dev.json` and `conditionalqa-documents.json` for the original questions, scenarios and archived policy text.
- `policy-24-fresh-regression.json` for the selected IDs, expected labels, snapshot selectors and initial chunk IDs.
- `native-policy-probe-results.json` for the existing benchmark namespace and per-policy source prefixes.
- `reviewed-policy-fixtures.json` for the reviewed excerpt references and decision adapter.

Use the repository dependencies, the cached `all-mpnet-base-v2` encoder, and a `VECTORPRISM_PG_DSN` pointing to the database that contains the frozen index. Record the Git commit, dependency versions, and input checksums alongside the new receipt. Copy the local artifacts into a separate checkout or save existing receipts before running. The runner writes `policy-24-reasoning-panel.json` beside its inputs.

~~~powershell
$env:PYTHONPATH = "src"
$env:PYTHONIOENCODING = "utf-8"
python output/ai-discovery/policy-revisions/replay-policy-conceptual-frontier.py
~~~

The runner supplies each original question and scenario, scopes retrieval to its assigned policy, and reuses the recorded snapshot. It applies staged CPU recovery with trace logging and uses reviewed claim plans in an isolated approval namespace for the cases where plans were supplied. This is a reviewed benchmark adapter. Running plain `app.ask(question)` is a separate baseline. Keep the generative fallback disabled when reproducing the CPU-only run. [Recovery implementation](verified-partial-policy-recovery-spec.md) · [Case-level evidence review](verified-partial-policy-answers-review.md)

## Score and report the run

1. Require all 24 original IDs in order, with one record per case. Compare `full_decision` with `expected` for exact first-turn agreement. Report `status`, the raw reply, citations, and the stage that produced or withheld the decision. Surface unavailable storage or missing rows as run failures.
2. Compare with the recorded misses `dev-4`, `dev-28`, `dev-119`, `dev-33`, `dev-216`, and `dev-86`. Report any of the original 18 matches that regress. The archived reviewed replay returned partial answers for deputyship, VAT and employment. A partial answer can support an individual claim while leaving the requested decision open.
3. Track follow-ups separately. The executed deputyship test uses structured confirmations of court appointment and the application to manage the account. The VAT, customs and employment probes supplied simulated details and retained their unresolved evidence gaps. Capital gains and land-registration dialogues in Appendix B are proposals. Preserve the original 24-case denominator.
4. Keep Conceptual Frontier and the 18-node reasoning receipts advisory. The exact-label score comes from the reviewed decision path. For a model comparison, use the separate full-document packet protocol and withhold reference labels and prior replies. Record omitted cases explicitly. [Model comparison protocol](policy-model-comparison.md) · [Saved model replies](articles/policy-workflow-model-evaluations.json)

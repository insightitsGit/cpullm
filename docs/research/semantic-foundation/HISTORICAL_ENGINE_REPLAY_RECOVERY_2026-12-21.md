# Historical engine replay recovery

Original weighted-policy result committed in 9583462d0faa8ab94ca3dcda5bbaaf9e85035297:
top-five 15/24; dense top-ten 17/24; full document 18/24. The evaluator was
supplied manually reviewed predicates, facts, unresolved values, and cited
source clauses. The current raw-language test is not that protocol.
The frozen replay spec was committed at 7918482d63a620145e7e2b634ef4a7258c0bb247
and explicitly identifies the original live runner and input bundle as local
research artifacts. The historical repo does not contain the reviewed
fixture, native probe result, fresh-regression input or original snapshot.
No push workflow runs were returned for these original commits.
The archived decision is not a fresh execution result.

Run the dedicated historical reviewed engine diagnostic on the same branch:
- Checkout the historical revision above and the current revision separately,
  install their actual dependencies, no SUN overlay or foundation extension.
- Execute the pre-SUN policy, publication, staged-recovery and weighted-link
  tests; execute all three available original authored reviewed predicate
  controls (dev-132, dev-136, dev-224) on the hash-pinned public corpus.
  Separately verify that each reviewed clause occurs in the engine's chunks.
- Reingest and execute the 24 raw requests on both historical and current
  revisions, the same old historical prompt, source layout and scoring
  adapter. Report actual statuses, answers, retrieval recall and source
  parity. This is a controlled raw comparison, not a reviewed replay.
- Separate readiness gate uses exact public bytes, checks original checkout
  and records remaining missing assets. Do not simulate saved decisions or
  infer predicates/facts from labels or receipts.

Full historical 18-case acceptance remains blocked until the original local
bundle and verified snapshot are supplied. Do not claim 18 correct based on
old receipts or on three controls. Preserve original engine and all SUN
feature gates unchanged. If old raw accuracy is also zero while original
reviewed controls pass, the evidence supports protocol mismatch rather
than a demonstrated 18-to-0 product regression, not proof of absence of
any other bug.

## Source completeness and indexed reviewed replay (increment 2)

The paired historical comparison completed: both engines gave 0/24
recognized raw-language labels, both 3/3 original reviewed controls and
27/27 policy tests. Both ingested 17 documents and 187 exact regenerated
chunks, 95.65% mean top-ten evidence recall (23 measurable questions).
Old raw responses have a different status contract, so the raw-label
comparison is not an end-to-end equivalence proof.

New `probe-reviewed-source-replay.py` runs on both historical and current
revision checkouts. It verifies all source files against pinned public blob
hashes, original archived chunk IDs and available chunk hashes (24 of 187).
It ingests all 17 relevant documents, freezes a fresh timestamp, reads all
187 time-valid scoped rows and verifies exact equality to the regenerated
corpus. Output is a fresh manifest for every document/chunk, with content
hashes, source line hash, and whether the historical archive attests the
specific chunk hash. No statement that this is the missing original snapshot.

For each of 24 questions, retrieve scoped top 5 and top 10 and scan the
complete scoped document at the same timestamp. Execute the existing
`cpu_only_policy_replay.evaluate_reviewed` only for the three exact authored
controls in `reviewed_rule_control.REVIEWED`, with expected labels removed
from runtime inputs. Use exact source-span binding and the existing
PrismThinker policy evaluator, including explicit unknown assignments.
Replay source spans independently and test unrelated source scope refusal.
Score afterward. The other 21 receive a typed missing-input blocker, never
a fabricated predicate or decision. Record per-case source IDs/hashes and
evidence recall. Recheck source bytes after execution. No new runtime path,
no overlay promotion. The optional FactBridge import is moved to the
standalone comparison main, not needed by the reviewed evaluator.

The current CI gate now restores both original public files before readiness
checking: remaining blockers are three reviewed/snapshot input files and
the original snapshot manifest/database. Fresh manifests and three-control
receipts cannot satisfy the historic 18/24 acceptance gate.

## Increment 3: separate source-backed review recovery

All 30 repository branch tips were checked for the four historical reviewed
fixture/result files (120 lookups); none contained them. This is in addition
to prior commit-history and workflow lookup. The accepted historical 18/24
remains an archived result, not a fresh score. Restore the original reviewed
bundle and database/manifest from the local research environment if found.

New research-only artifacts:
- `review-drafts-v1.json`: dispositions for all 21 missing inputs, six newly
  authored executable candidates and fifteen deferred. These are not original
  or independently reviewed; neither draft outcomes nor old labels supply
  facts. Source and scenario bindings are pinned to the original public corpus.
- `review_recovery.py`: validate exact case coverage, source line references,
  scenario substrings, known/unknown fact consistency and label-free inputs;
  generate per-case review packets with complete numbered source, scenario,
  prompt/source fingerprints, candidate rationale and binding offsets.
- `--draft-review` on the existing diagnostic: use the **same existing**
  reviewed PrismThinker evaluator and live scoped source-span verification at
  top-five, top-ten and full-document retrieval. Check negative source scope.
  Record exploratory label agreement only after inference, in a distinct
  receipt and summary. Draft counts cannot enter original control statistics
  or fulfill the historical gate. No production imports, ingestion writes
  beyond the existing fresh benchmark, or changes to the original pipeline.
- The paired CI run publishes `review-packets.json` and
  `draft-review-receipt.json` separately from the original three-case receipt.

Review candidates deliberately retain uncertainty. In particular, a PAYE
closure rule involves an unresolved time/reporting condition and new-employer
applicability; the septic-tank rule requires verified compliance conditions.
The current legacy adapter supports only one unresolved Boolean, so compound
conditions are explicitly marked as draft limitations. Complex cases (e.g.
VAT tax relief versus refund, import versus export jurisdiction, changing a
registrant versus registration eligibility) are deferred rather than guessed.
Independent human/source review and structured multi-fact bindings are needed
before any test candidate can be promoted. Prior outcomes were known in the
project; this is not a blinded independent benchmark or evidence of
generalization. No historical acceptance change.

# Historical route audit and isolated standalone SUN comparison

CI #46 (50679133505), commit e596fbbd37f8346a8cfc4b882cb7f7818d175282.
All native and regression steps passed. 17 documents, 187 exact original
chunks were reingested in every arm.

| Arm | Top-10 evidence recall | Visible evidence recall | Exact raw answers | Unlabeled | Insufficient |
|---|---:|---:|---:|---:|---:|
| Structured | 98.55% | 39.13% | 0 | 24 | 0 |
| Historical | 95.65% | 0% | 0 | 24 | 0 |
| Legacy scenario | 98.55% | 100% | 0 | 24 | 0 |
| Context handoff | 98.55% | 13.04% | 0 | 21 | 3 |
| Context handoff plus SUN | 98.55% | 13.04% | 0 | 21 | 3 |

The scorer classifies an explicit insufficient decision as a mismatch when
the archive expects yes/no/conditional. There are no incorrect definitive
answers in these arms. The old metric remains for compatibility; new
abstained and definitive_wrong fields disambiguate it.

Context handoff retained 17 scenarios, but only dev-78, dev-163 and
dev-204 reached an unresolved normal response with passages, and the
unchanged post-engine SUN gate admitted exactly those three. All three
retrieve their annotated evidence in that arm (100% per-case); no verified
candidate/answer was returned. The remaining 21 clarified. Seven were not
admitted by the handoff: dev-50/4/95/28/17/216/86.

Independent SUN diagnostics in the line-layout probe show one compiled
goal, no verified candidates, 24/24 original/shadow parity. Original
controlled condition and compiler suites passed 26/26 and 16/16. The
reviewed 18/24 score still lacks original independently reviewed inputs.
Do not equate this score with raw language accuracy.

## Decision

Keep the experimental context handoff disabled by default rather than
replacing the better scenario retrieval mechanism. Do not loosen the
protected clarification gate or make the standalone specialist a native
fallback. No runtime engine changes are made in this increment.

## Next measured experiment

Use existing trusted run_semantic_understanding as a separate, explicit
provider with original 187-chunk corpus in two isolated fresh namespaces,
with the modal binding extension off and on. Keep all other research flags,
source bytes, order and per-question caller scope identical. Record scored
primary responses for the existing five arms separately; never report
standalone candidates as native accuracy. The standalone entry point calls
the existing scenario executor, with PrismResonance, semantic graph,
compiler and reasoning hops; validate its actual annotated evidence
coverage rather than assuming its recall equals the legacy arm.

For each case store exact source IDs, candidate status, compiled goal and
scenario/source rejection diagnostics, modal sense targets/hops and
independently replayed decision, if any. Assert no promotion, no resonance
write/coactivation/consolidation, and scoped source IDs; no gold label or
annotation is passed to the provider. Compare matched IDs before/after.
Full standalone receipts are retained as CI artifacts. Report verified
candidates separately from correct definitive native answers.

CI #47 native modal controls and paired research step passed as of the
audit; full downloadable logs/results were not yet available. The next
compiler change should be selected from those traces and the paired
grouped experiment, not inferred from retrieval alone.

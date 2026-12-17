# Screening results for the held-out policy pilot

Model: local Qwen3-4B (`Qwen3-4B-Q4_K_M.gguf`). Eight frozen synthetic policies, four witnesses per screen, eight untouched holdout worlds. The three screens execute the same draft. These figures are the automated comparison only. The human review arm has not been run.

## Original drafts

Seven of eight drafts failed to compile: the override was cyclic or named a rule that was not in the draft. Those seven were not screened.

`replacement-supplement` compiled. Its holdout disagreed with the coded expectations. Random selection, draft-only selection, and source-first selection each passed that draft, with no witness disagreement inside the four screening cases. Every screen let the one holdout-defective draft through.

## Format-only retry

The seven drafts that failed compilation were drafted again with every override forced to null and with exceptions written as mutually exclusive conditions. The retry reused the original source-selected cases and the same holdout. It supplied no test cases and no expected outcomes.

All seven retry drafts compiled. All seven were holdout-defective.

| Screen | Flagged a holdout-defective draft | Let a holdout-defective draft through | Witness disagreements |
|---|---|---|---|
| Random | 7 | 0 | 14 |
| Draft-only | 7 | 0 | 16 |
| Source-first | 6 | 1 (`return-credit`) | 10 |

On these seven drafts, source-first caught fewer defects than the other two screens. The one miss is `return-credit`.

## Combined, original draft kept when it compiled

Eight compilable drafts, and all eight are holdout-defective. The original `replacement-supplement` result is kept. The other seven use the retry.

| Screen | Flagged | Let through |
|---|---|---|
| Random | 7 | 1 (`replacement-supplement`) |
| Draft-only | 7 | 1 (`replacement-supplement`) |
| Source-first | 6 | 2 (`replacement-supplement`, `return-credit`) |

Witness disagreements in the combined set are 14, 16, and 10. The original screen of `replacement-supplement` added none.

A four-case screen did not separate the arms in the direction the pilot was set up to look for. Source-first was the only arm that cleared a defective retry draft, and it also cleared the one original draft that compiled.

No compiled draft was clean on the holdout, so this run has no false flag of a holdout-clean draft to compare. Every miss below is a holdout-defective draft that a screen cleared.

## What the two cleared drafts got wrong

`replacement-supplement` is the original draft. The policy denies a replacement only when the model is discontinued and the damage is undocumented, and it says the supplement establishes nothing else. The coded expectation is `insufficient` whenever that exclusion does not apply. The draft added a second deny for discontinued models whose damage is documented, and cited the clause that says the supplement does not decide those cases. The four holdout failures are exactly those four worlds (`1100`, `1101`, `1110`, `1111`): expected `insufficient`, actual `deny`.

Those four worlds were not in the screening pool. The frozen split put every discontinued-and-documented world in the holdout, so no selector could have run one. Each screen did include the real exclusion, discontinued and undocumented, and a world where the model is not discontinued. Those agreed with the expectation.

`return-credit` is the retry draft that only source-first cleared. The draft allows a verified purchase inside the window, and separately allows a final-sale item that is defective, without repeating the verification and timing requirements. It also denies a missing purchase, a late request, or a non-defective final sale. On a world where one allow and one deny both apply, execution returns `conflict`. The holdout failures are `1011` (verified, late, final, defective) and `1110` (verified, in window, final, not defective).

The two holdout worlds were not in the screening pool either. Inside the pool, `0011` (unverified, late, final, defective) does produce the same overlap, and random and draft-only both ran it. Source-first selected `1101`, `1111`, `0110`, and `0100`, where the rules do not overlap.

The same overlap shows up on the other retry drafts. Holdout failures are `conflict`, where two rules apply at once, or `insufficient`, where the draft leaves a denial uncovered. Random and draft-only saw at least one such witness in every retry draft. Source-first saw one in six of the seven, and missed it on `return-credit`.

Receipts: `pilot-results.json`, `pilot-format-retry-results.json`, `pilot-frozen-cases.json`.

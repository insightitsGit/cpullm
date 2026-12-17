# Foundation follow-up: original benchmark and discovery gates

2026-12-17. Base CPU-LLM `31c17486ade6f3fac29489c63989c5a0db5ffcf0`.

## Observed results (not a success claim)

The completed 100-question HotpotQA experiment (Actions run 50113072404, job 154514919184) returned identical metrics in B2, F1, F2 and F3: mean support recall 0.7348333333333332, complete support 49/100, support relation sentences 46/100, graph support 35/100. The previous pilot run 50112413722 returned the same numbers. The 52 focused regressions passed, but the semantic foundation did **not** improve this benchmark.

The original frozen ConditionalQA source is the 24-case replay spec and its recorded receipt, with 18/24 exact reviewed first-turn labels. The six old misses are dev-4, dev-28, dev-119, dev-33, dev-216 and dev-86. The public dataset release supplies the same 24 IDs and 17 archived documents; the exact public blobs are hash-checked by the new runner. The original reviewed fixtures, frozen PostgreSQL index, seed chunk catalog, and snapshot are not checked into Git. Do not equate this new native replay with the 18/24 reviewed decision adapter. Use a paired comparison between both fresh arms.

Directly calling the bundled graph interpreter on all 24 original question+scenario pairs showed 0 actionable queries (no variants, typed lookup, or directional relation request). No gold answers were supplied to the interpreter. The seed supports a handful of film-credit and physical-impact templates, not general policy: condition, exception, actor/action/object, applicability, scope, polarity, and time need domain-independent semantics and source-backed extraction. This is a concrete coverage limitation; the native run tests whether the actual downstream pipeline differs despite that limitation.

## Next experiment

`probe-foundation-24.py` runs an actual CPU-only scoped appliance, re-ingests archived source paragraphs, uses the same original questions/scenarios, and separately scores gold text recall, conservative exact native decision labels, unscored replies, statuses and citations. Foundation off and both are isolated in fresh PostgreSQL schemas. No answer label, prior reply, reviewed fixtures, or gold evidence is supplied to the query. Scope and storage exceptions must fail loudly. Native replies that cannot be mapped conservatively to a label are recorded as unscored, not silently counted as wrong or correct. Compare both receipts, not only a green workflow.

## Open mathematical problems

The prior Frontier/Discovery Synthesis report `docs/research/open-problems-frontier/REPORT.md` evaluated 14 prompts across four mathematical conjectures and related topics. Its verification found no progress on the four problems. The original local corpus (2,826 passages, 2,799 sources), seed corpus and database snapshot are not provided in this Git checkout; the run script and old receipts remain. Reconstruct the frozen corpus before a like-for-like discovery rerun. A hypothesis, citation, or nonempty reasoning trace is not a proof or a scientific result. Never mark a conjecture solved without independent proof validation.

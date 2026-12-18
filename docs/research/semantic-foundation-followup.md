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

## First native replay completed

Actions run 50116599530 (commit 80572220f8ea40e134703fa70b4e285913c619f2) completed both arms, with identical per-question metrics: 1,951 chunks each; all nonempty gold evidence sets fully present; mean top-10 evidence recall 0.5214257964257965; returned pipeline passage recall 0.02898550724637681; 21 unlabelled replies, 19 missing top-level statuses, 2 explicit clarifications and 3 insufficient-evidence receipts; no conservative exact matches. These are NOT 0/24 semantic accuracy measurements, since the original reviewed decision adapter is absent and most native replies never reached a label. Artifact review showed 16 missing-top-level-status replies asked for a full entity name and 3 asked for explicit Context/Questions formatting; the two explicit clarifications also asked for a full entity name. This is a separate routing/response-contract issue. A second paired run uses the documented Context/Questions wrapper without changing any question/scenario or the explicit top-10 retrieval probe, and captures reply and top-level statuses separately. The public document SHA-256 was independently verified equal to the original travel handoff checksum `1c977c1b14738b9ce1e53336c5abf3b3de34b72ee24985e7de6d8fae30856c59`; all 24 question and scenario strings matched the published appendix after whitespace normalization.

The pilot foundation's direct extractor also emitted zero new typed assertions from 2,161 sentence segments (1,951 nonempty archived lines; 610 segments matched its conservative modal/negative gate). This is a direct template coverage audit, not a count of all existing legacy graph facts.

The original AI-bottlenecks Frontier/Deepen comparison is launched separately on `research/semantic-foundation-ai-bottlenecks` (run 50116836854), on the restored 64-paper corpus with the three broad prompts and one energy/memory-scoped follow-up. Neither a passing CI test nor a nonempty hypothesis proves novelty or resolves an open AI problem.

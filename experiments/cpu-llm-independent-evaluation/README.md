# Independent evaluation of cpu-llm 1.17.0

**Status:** T1, reproduction and boundary test. 31 December 2026. Run by an AI agent at the request of this repository's account holder, so it is independent of the code but is not third-party certification.

**Result.** Strict mode was reliable on every case in its documented question form. Ordinary mode answered none of 16 natural questions about real research abstracts, and it can silently change a question into a different one and answer that. In its current form the package suits exact lookup in structured records, not literature question answering.

## What was run
The PyPI package with default settings, 40 PubMed abstracts on aphasia plus 5 fictional registries, and 60 cases frozen by hash before the first run ([protocol](PROTOCOL.md), [cases](cases.json)). The comparison is plain semantic search with the same encoder.

| Set | cpu-llm | Plain search |
|---|---|---|
| A. Natural questions, answer present | 0/16 | 6/16 |
| B. Documented strict form | 10/10 | 9/10 |
| C. Evidence absent: abstains | 12/12 | 9/12 |
| D. Misleading premise | 8/8 | 5/8 |
| E. Real and apparent conflicts | 5/8 | 4/8 |
| F. Find and cite the source | 0/6 | 3/6 |
| **All** | **35/60** | **36/60** |
| Wrong among answers given | 5/17 | 17/41 |

Both runs of cpu-llm gave identical status and text on 60 of 60 cases. Sets C and D reward refusing, and ordinary mode refused most things, so those scores do not show that it recognised missing evidence. All 12 correct answers cited the right document, and no cited quotation differed from its source. Intervals are in [raw/SCORES.txt](raw/SCORES.txt).

## Defects, most serious first
1. **A correct question is rewritten and the wrong one answered.** The spelling corrector (`src/cpu_llm/typos.py`) replaces a word absent from the corpus with a one-edit neighbour. In a separate probe this gave a confident wrong-term answer for 6 of 12 pairs: height/weight, afferent/efferent, abduction/adduction, dysphagia/dysphasia, mode/node, ileum/ilium. Height becomes weight even when the corpus contains "height", because `_ATTRIBUTE_SLOT` fires before the vocabulary check. `typos` records the change; `reply.text` does not mention it. Strict mode was safe on all 12. *Suggested fix: ask "did you mean", never substitute one real word for another.*
2. **Answers with no citation and no status.** 5 of 17 answers had `answer_status: None` and empty `answer_evidence`, though `judgment.outcome` was `answered`. All five were wrong or irrelevant. Consumers are told to branch on `answer_status`.
3. **Stitched text.** Case F01 returned "The session count of the Farrow study is 30. it is 15. The accuracy of the Imber model is 81% in the training cohort. The dropout rate of the Corwen study is 9%. it is 62% in the external cohort." The fragments come from different records, and the pronouns now point to the wrong ones.
4. **Common question shapes are refused.** "How many ..." and many "What/Which X did ..." questions return "This question type is not supported yet". `deep=True` did not rescue any of the 16.
5. **"Cite the source" is corrected to "Site the source".** Removing the phrase turned the wrong answers into refusals, not correct answers.
6. **Ordinary-mode citations lack the documented fields.** They carry `span` without offsets or hash; strict mode carries all of them.
7. **Conflicts.** Three of four real conflicts were caught; ordinary mode missed one that strict mode caught. "10 minutes" against "600 seconds" was reported as a conflict.
8. **Report selection.** In an exploratory run, the first page of "Write a detailed report about lesion volume and aphasia severity" quoted five papers, including one on brain tumour resection, and left the one paper in the corpus on exactly that question off that page. More pages were available and were not read. The report was correctly marked `partial`.

Frontier returned no hypotheses on this corpus for two anchors. With 40 abstracts that is expected and is not evidence against it.

## "Zero hallucination"
The README limits this phrase to the strict contract. In 19 strict cases nothing was invented. That is consistent with the claim but far too few cases to establish it. It does not hold for ordinary mode, given defects 1 and 3.

## The project's own tests
On commit `b4cc803` with Python 3.12, PostgreSQL 16 and pgvector 1.0.0: **1,966 passed, 11 failed**, and the rest skipped, expected failures or not reached. One ECDSA test (`test_bootstrap_loop_consumes_leaks_and_recovers_full_nonces`) did not finish in 5 minutes, so the tests after it in that file were not run. The failures are 5 in `test_design_connections`, 2 in `test_deepen`, and 1 each in `test_frontier_deepen_v2`, `test_access`, `test_agent_docs` and `test_pipeline`. Whether they come from the code or from this environment was not investigated.

## Cost
Start 11 s, ingest 50 s for 45 documents, median 0.25 s per ordinary question, 1.2 GB peak in the main process (worker processes excluded), on 4 CPU cores. Questions were answered with Hugging Face access disabled. Ubuntu's packaged pgvector (0.6.0) is too old; 0.7 or later is needed. Windows was not tested.

## Limits
Sixty cases, one domain, abstracts only, one author for questions and keys. The author had seen a toy smoke test first (disclosed in the protocol). Set B uses the software's preferred form. The short fictional records share the corpus with the abstracts and may have attracted some ordinary-mode answers. Spelling probe pairs were chosen to be confusable, so 6 of 12 is not a rate for ordinary use.

## What would change this
Raise: answer set A at 60% or better with correct citations, and pass the spelling probe. Lower: a wrong strict-mode answer in a larger independent set.

## Reproduce
```
python fetch_corpus.py                 # writes pubmed.json; new papers may change the corpus
python build_benchmark.py pubmed.json  # compare with FROZEN.sha256
python run_engine.py r1; python run_engine.py r2; python baseline.py
python probe_rewrite.py; python second_chance.py
python score.py r1 r2 baseline
```
Abstracts are not redistributed here for copyright reasons.

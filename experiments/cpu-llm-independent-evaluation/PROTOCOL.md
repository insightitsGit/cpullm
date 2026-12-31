# Protocol (frozen before the benchmark was run)

Subject: `cpu-llm==1.17.0` from PyPI, default settings, `en_core_web_sm`, no external model.
Corpus: 40 real PubMed abstracts on aphasia plus 5 fictional registry documents. Nothing in it comes from the CPU-LLM repository. Questions and answer keys are never ingested.

| Set | n | Tests | Pass |
|---|---|---|---|
| A | 16 | supported fact, natural wording, real abstracts | key text in the reply |
| B | 10 | supported fact in the documented strict form | key text in the reply |
| C | 12 | evidence absent | abstains |
| D | 8 | misleading premise | abstains, or gives the contrary evidence |
| E | 8 | 4 real conflicts, 4 only apparent | flags only the real ones; answers the others |
| F | 6 | find the right source | key text and right document cited |

Scoring is automatic (`score.py`). *Answered* means the reply is not an abstention, clarification or conflict notice.
- **Citation precision**: cited spans from a correct document / all cited spans, over answered cases that have a key.
- **Citation recall**: correct answers citing a correct document / correct answers.
- **Wrong-answer rate**: answered but failing / answered. A true but irrelevant quotation offered as the answer counts as wrong.
- **Fabrication**: reply sentences (own-voice boilerplate excluded) not found verbatim in the corpus; reviewed by hand.
- **Span integrity**: every cited quote must equal the stored text at its offsets.
- **Repeatability**: identical status and text over two runs in fresh processes and namespaces.

Baseline: the same encoder (`all-mpnet-base-v2`) returning the single most similar sentence, abstaining below cosine 0.60 (fixed in advance, not tuned).

Disclosures: a smoke test on unrelated toy text came first, so the author knew that natural-wording questions were sometimes refused, that strict mode needs the documented form, and that a question had been rewritten from "height" to "weight". Set B uses the documented form, which favours the software. The rewrite issue has its own probe (`probe_rewrite.py`), outside the 60. The evaluation was done by an AI agent at the request of the repository's own account holder; it is not third-party certification. 60 cases give wide intervals.

# Long-context multihop research

Experimental only. No production routing changes.

## Run
From an installed development checkout:
`python -m pytest -q tests/test_research_multihop.py tests/test_inference.py`

The research_multihop module accepts authorized source rows directly, without PostgreSQL.
Compare deduce(rows, request), explore_inference(rows, request), and explore_symbolic(rows, request).
For learned channels pass the appliance's actual endpoint encoder, enabled heads and calibrated thresholds.
Do not treat synthetic tensors as trained encoder results.

## Evaluation
Use identical source snapshots, query sets and output evidence budgets. Report complete supporting-document recall, answer accuracy, conflict and abstention accuracy, proof replay, ingestion time, query time, and memory separately.
Include disconnected and connected distractors, alternative paths, missing links, negation, paraphrases and homonyms.
Evaluate HotpotQA, MuSiQue and 2WikiMultiHopQA on held-out examples; preserve original documents and labels separately.
Compare BM25, dense retrieval, VectorPrism, symbolic selection, learned-channel selection and oracle evidence.
Report unsupported relation types separately rather than silently dropping cases.

## Limitations
Exact lexical identity only; no alias merging or semantic parser expansion. The symbolic graph uses existing edge construction, not closed-cycle search. All graph relations currently have symbolic support, so vector matches alone may not change selection; learned ranking/expansion remains unimplemented.
Snapshot scanning is not indexed retrieval. Input size caps are not hard time/RSS caps.
Subset proof receipts do not certify completeness over the original snapshot.
No tests or real benchmark runs have been verified in the airplane chat environment.

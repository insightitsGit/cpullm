# CPU-first keyphrase fallback

Status — Proposed. Local YAKE pilot completed.

## Purpose

Use local Python keyphrase extraction to recover relevant evidence when CPU-LLM's first search is insufficient. CPU-LLM owns retrieval, policy evaluation, and citation. The extractor supplies search hints. The original question and scenario remain the inputs for deciding the case.

## Extractor

Prototype with YAKE. It ranks phrases using statistics from a single input and needs no model weights or external service. Use bounded unigram to trigram extraction and compare it with the existing dictionary and a simple phrase baseline on short questions. KeyBERT is a possible benchmark comparator if semantic ranking warrants embedding work. VectorPrism already handles semantic retrieval. [YAKE documentation](https://oss.inesctec.pt/yake/) · [KeyBERT documentation](https://github.com/MaartenGr/KeyBERT)

## Request flow

1. Run standard retrieval, phrase masks, and any configured policy link expansion. Retain the initial ranked results and the original case.
2. On insufficient evidence, extract keyphrases locally. Run extraction over the question and scenario separately when the caller supplies those fields. For the single-message API, extract from the original text and preserve recognizable question clauses. Keep dictionary-masked multiword actions intact and give explicit question phrases priority over background details.
3. Build up to two short search hints. Prioritize the action and its object, the relevant actor, and the origin and destination when explicit. Use separate hints for separate asks when the budget permits. Preserve exact values and applicability conditions in the original evaluation input. A candidate phrase can omit incidental details because it only affects ranking.
4. Submit hints through the existing retrieval and guard path with the same authorized source scope and snapshot. Preserve the original top five, deduplicate by chunk ID, and admit alternate hits within the existing budget. If extraction yields no usable hint or fails, retain the original result. Skip the retry on blocked requests, access errors, or a pending clarification.
5. Re-run the existing evidence checks and policy evaluation against the original request and the merged chunks. Adopt a changed decision only when the existing evidence and audit checks pass. Record which hints and chunks were tried, newly admitted chunk IDs, the outcome, and the stage latency in the benchmark trace.

An optional LLM can normalize extracted phrases to policy terminology after the local retry. Its input is a structured list of candidate phrases grouped by question and scenario. It supplies bounded search hints under the same guard, scope, and evidence checks. CPU-only mode runs through step 5 without a model call.

## Validation

Replay the frozen 24 cases with fixed rules, facts, source snapshots, and candidate budgets. Compare the dictionary and weighted baseline, the local extractor, the optional phrase-only translator, and the full-document control. Measure reviewed-clause recall at the candidate budget, new evidence admitted, decisions changed, regressions, and added latency. Include held-out short questions with multiword verbs, compound requests, directional geography, and negation before enabling by default.

The current combined retrieval baseline is 18/24, equal to the full-document control. A live Qwen phrase-only pilot on the six mismatches changed zero decisions. For the capital gains case, `capital gains tax` put the reviewed chunk third and `capital gains tax main home inherited property` put it first. The original query also found it first. Score clause recovery separately from decisions so a missing scenario fact or missing rule is visible even when the right chunks rank highly. [Policy ingestion benchmark](approved-policy-ingestion-spec.md#combined-retrieval-regression)

## First YAKE pilot

YAKE 0.7.3 ranked English phrases up to three words long from the question and scenario independently. The pilot joined each field's top three phrases into a single hint, searched up to five hits per hint, preserved the existing top five, and applied a ten-chunk cap. It used reviewed facts and the original question for evaluation and made no LLM calls.

On the six existing mismatches, YAKE admitted two new chunks each for deputyship and mobility vehicle VAT. The other four admitted no new chunks. All six decisions remained insufficient. The extraction step took about 2–10 ms per case in this run, excluding retrieval and evaluation. Overlapping phrases produced repeated terms, and scenario hints sometimes emphasized background details, such as a wedding anniversary or a coffee bar. A wider evaluation should compare the raw ranker with dictionary-aware phrase selection and report reviewed-clause recall. This pilot did not exercise the 18 previously matched cases, so it provides no all-case regression result.

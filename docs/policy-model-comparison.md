# ConditionalQA comparison of CPU-LLM, Gemini, GPT, and Claude

Recorded December 4, 2026. This is a development comparison on a frozen 24-case selection across 17 archived policy documents.

## Results

- **CPU-LLM — 18/24 exact benchmark labels.** The CPU-only replay used reviewed rules and facts with retrieved evidence. The full-document reviewed control also scored 18/24.
- **Gemini — 15/24 exact labels.** The saved chat response contains all 24 cases and 154 valid source-line references. The model variant and generation settings were not recorded.
- **GPT-6.2 Sol — 12/24 exact labels.** A fresh Codex CLI session received the same packet and returned all 24 cases and 114 valid source-line references.
- **Claude — 10/23 exact labels returned.** The pasted response omitted `dev-17`. Its 115 citation references all resolve to valid lines in the assigned documents. The model variant and generation settings were not recorded.

On the 23 cases all four systems returned, the exact-label counts were CPU-LLM **17/23**, Gemini **14/23**, GPT **12/23**, and Claude **10/23**. None of the language-model runs matched a benchmark label that CPU-LLM missed. This measures exact labels on this case set. A valid reference shows that the line exists. The citation must also support the claim and apply to the scenario.

## What the responses show

- **`dev-28`, deputyship.** All three language models returned `no` and explained that a deputy cannot hand over management directly. The archive distinguishes that act from appointment by the Court of Protection and a later application to manage the account. The benchmark's `yes` reads the question as asking whether succession is possible.
- **`dev-119`, mobility-vehicle VAT.** Gemini and Claude returned `insufficient`. GPT returned `partial` and separated own-use VAT relief for certain eligible goods from the unresolved vehicle eligibility and refund. CPU-LLM's separate reviewed-claim pilot likewise returned a conditional own-use statement. The home-installed-aid rule is a different rule and is not evidence of vehicle eligibility.
- **`dev-216`, customs.** All three models abstained and identified that the supplied rules cover goods entering the UK. The shipment was from the UK to South Africa. The benchmark expects `no`, while the supplied source leaves destination-country duty unresolved.
- **`dev-86`, employment email.** All three models returned `partial`. The email can help evidence the agreed employment terms. Any written-statement compensation discussed in the source depends on a separate successful claim, and the supplied evidence leaves the individual grievances unresolved.
- **`dev-118`, airport VAT refund.** All three models returned `no`; CPU-LLM matched the expected `insufficient`. The archived departure procedure requires more than receipts, but it does not resolve whether someone can act for the visitor. A narrowly scoped statement about receipts alone is different from deciding the delegation question.
- **`dev-4` and `dev-33`.** All three models used `conditional`. The house-sale answer turns on main-home status and any gain. The farm question requires distinguishing an update procedure from a general duty to update.

## Protocol and artifacts

The models received the complete numbered policy document for each case in one multi-case packet. The packet excluded expected labels and prior replies. CPU-LLM used reviewed policy logic. Its score is a baseline for that workflow, so the totals do not isolate the effect of changing model weights. The case selection has already been used during development.

Local artifacts are under `output/ai-discovery/policy-revisions/`.

- `gemini-24-paste-handoff.txt` contains the common instructions, questions, scenarios, and frozen documents.
- `policy-24-5f9246a.json` contains the CPU-LLM replay.
- `gemini-24-score.json`, `gpt-24-score.json`, and `claude-24-score.json` contain the replies and per-case label and reference checks.
- `gpt-24-raw-reply.json` contains the unedited GPT output.
- `claude-dev-17-paste.txt` contains the missing Claude case. A reply collected separately should be marked as a separate session, while the original batch remains 10/23.
- `vat-dev119-ownuse-rerun-result.json` records the separate CPU-LLM partial-answer pilot.

For a follow-up, score verified partial answers, correct refusals, and unsupported claims separately from exact labels. Check rule applicability by actor, object, timing, and direction before counting a citation-backed statement as verified. Use the [independent review handoff](policy-claim-research-handoff.md) to define the claim-level reference judgments.

## Staged replay with three reviewed claim plans

The follow-up replay supplied reviewed plans for deputyship, employment evidence,
and own-use VAT relief to the same staged benchmark runner. The approved rules
were published from exact copies of the frozen excerpts in an isolated validation
namespace. The full-label score remained 18/24 with no regressions. The graph
returned verified partial answers on `dev-28`, `dev-86`, and `dev-119`.

The deputyship response distinguished prohibited direct handover from the
conditional appointment route. The employment response cited the offer-letter
rule without settling compensation. The VAT response conditioned own-use
relief on the item qualifying without granting a refund. These three partials
are tracked separately from the full-label score. Manually reviewed plans were
used. The remaining misses did not have claim plans in this run.

The local runner and receipt are `replay-policy-staged-with-claim-plans.py` and
`policy-24-staged-with-claim-plans.json` in the artifact directory above.

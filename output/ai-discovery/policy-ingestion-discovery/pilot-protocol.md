# Held-out pilot for source-derived policy review cases

The pilot tests whether a four-case screening budget is more informative when
scenario selection starts from the policy text. It does not measure human
review time or authorize policy publication.

## Automated comparison

1. Freeze eight synthetic policy documents. The fixture author specifies the
   expected decision for all 16 Boolean worlds per policy. A deterministic
   shuffle fixes eight eligible screening worlds and eight holdout worlds.
   The fixture is separate from the model prompts. This is a coded reference
   authored for the pilot, without an external adjudicator.
2. Ask the local Qwen3-4B model to choose four worlds from the screening pool
   using the source policy and fact assignments. That prompt receives neither
   the draft nor expected outcomes. Prompt Qwen separately to draft the rules
   from the policy clauses and fact vocabulary.
3. Put each draft through the CPU-LLM compiler and exact-span validation. Keep
   structural failures separate. For drafts that compile, compare the four
   source-selected cases against four cases chosen to cover draft branches and
   a fixed four-case sample. The three arms execute the same draft and use
   the same coded expectations.
4. Score against the eight untouched worlds. A screen flags a draft if at
   least one witness disagrees. Record which holdout-defective drafts each
   screen lets through. A flag on a holdout-clean draft can still identify a
   real issue in a screening world. Keep both sets of errors visible.

The format-only retry is a separate diagnostic introduced after initial
compilation failures. It constrains override fields to null and requests
mutually exclusive conditions. It supplies no test cases or expected outcomes
to the drafting model and reuses the original screening selections and holdout.
Report original and retry results separately before describing the combined
screening results.

## Human review comparison

Randomly assign the same frozen drafts across two review conditions, with
different reviewers handling the same draft in each condition. Alternate
conditions across policies for each reviewer and give both conditions the
complete source and draft. One condition receives a source-derived review
packet with the four case disagreements and exact source clauses. The other
uses full review and can inspect the complete source and draft without that
packet. Keep holdout cases and judgments concealed from both groups.

Record active review time, final dispositions, edits, and any request for more
evidence. An independent adjudicator should check the approved rules against
held-out decisions and source applicability. Compare elapsed reviewer minutes
per draft and the rate of incorrect approvals. Predeclare an acceptable error
margin and sample size before running the human study. Model response times
in the pilot receipts measure inference time only.

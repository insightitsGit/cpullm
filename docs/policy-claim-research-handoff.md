# Consulting handoff for verified partial policy answers

## Research question

How can CPU-LLM automatically turn a policy question into independently verifiable claims and return the supported parts when the full question remains unresolved?

The current system uses Grammar Logic to preserve the question's subject, action, and object. Recursive retrieval searches keyphrases independently and retains scoped evidence across retries. The reviewed policy path evaluates each claim with PrismThinker and checks its governing excerpts with PrismShine. The current router selects caller-configured claim plans by matching phrases in the grammar blueprint.

The frozen 24-case replay scored 18/24 before and after this change. A separate live pilot returned a conditional partial answer for one case using a manually reviewed rule and configured claim plans. That pilot establishes that the components can work together. It is not an estimate of automatic coverage across the benchmark.

## Work for independent reviewers

1. **Evidence reviewer.** For each of the six unresolved cases, read the original question, scenario, and exact scoped chunks. Identify the distinct decisions or background claims the user needs. Mark each as supported, conditional, insufficient, or ambiguous. Record exact chunk IDs and source spans, the rule's scope and conditions, and any missing fact or rule. Note potential mistakes from combining claims in adjacent paragraphs that govern different actions.
2. **Architecture reviewer.** Propose a reusable way to generate and match claims from Grammar Logic. Compare deterministic parsing and reviewed templates with an optional model that proposes typed claim records. Identify what CPU-LLM can validate directly and where review or user confirmation is needed. Examine how the current phrase-matching router behaves under paraphrases, actor swaps, negation, and changes in geography or timing.
3. **Evaluation reviewer.** Design a frozen evaluation with separate metrics for full decisions, verified partial conclusions, correct refusals, unsupported claims, and targeted clarifications. Compare no-LLM mode with any optional model using the same evidence, permissions, and budgets. Include the 18 previously matched cases as regression controls, and use held-out paraphrases and reordered scenarios to check generalization.

## Six cases to review

- `dev-4` — capital gains tax when selling a home after inheriting another.
- `dev-28` — passing property and affairs deputyship to a brother.
- `dev-119` — reclaiming VAT paid on a mobility vehicle bought by a carer.
- `dev-33` — updating a farm's registration after purchase and before rental.
- `dev-216` — customs duty on a gift sent from the UK to South Africa.
- `dev-86` — using an employment email as evidence and obtaining compensation.

For a blind evidence review, provide only case IDs, original questions and scenarios, scoped chunks, and snapshot identifiers. Hold back expected labels, earlier assistant replies, and benchmark traces until the reviewer submits their judgments. Label a review as informed if the reviewer has already seen those materials.

## Return format

For each case, return a short evidence record with these fields:

- Case ID and the original user question.
- Claim text, actor, action, object, and relevant scope or timing.
- Proposed status and any conditions or assumptions.
- Exact chunk ID and quoted evidence for each supported claim.
- A missing fact, a missing applicable rule, or the smallest clarification that would change the answer.
- A checked paraphrase or counterexample that would expose a false match.

Return one integration proposal with input and output fields, where it attaches to the existing pipeline, and a test that would falsify its expected benefit. Separate repository observations from design proposals. Keep the frozen-source result separate from any experiment that adds new research sources.

## Maintainer references

These materials contain prior results or answers. Keep them out of the blind evidence packet.

- [Grammar Logic Node](../src/cpu_llm/grammar_logic.py)
- [Recursive retrieval](../src/cpu_llm/recursive_retrieval.py)
- [Reviewed claim router](../src/cpu_llm/blueprint_claims.py)
- [Per-claim evaluation](../src/cpu_llm/policy_claims.py)
- [Approved policy design and evidence checks](approved-policy-ingestion-spec.md)

In the local experiment directory `output/ai-discovery/policy-revisions`, use
`policy-24-blueprint-routing.json` for the regression replay,
`vat-blueprint-live-result.json` for the live partial-answer pilot, and
`conditionalqa-dev.json` with the indexed source snapshot to assemble blind case inputs.

## Completion criteria

Deliver reviewed claim records for all six cases, one proposed integration, and a reproducible scoring plan. The first acceptance test is preservation of every previously matched decision and citation-backed partial answers wherever the frozen evidence actually supports them. A case with the wrong jurisdiction or no applicable rule must remain unresolved.

# Approved policy ingestion

Approved policy ingestion is for documents a curator explicitly designates as policy sources. It adds a review step between ordinary VectorPrism ingestion and deterministic policy execution. An original document remains the evidence of record. The published manifest is the reviewed interpretation of that specific source snapshot.

## Draft a policy

1. Ingest the original document normally under a stable, tenant-local source slug.
2. Call **Appliance.draft_policy** with the source slug, topic, extraction callback, inclusive effective start, and optional exclusive effective end. Local callers may supply a provider or a local model. **llm_policy_extractor** wraps a completion function that accepts one prompt and returns JSON text or a decoded object. The application sends only the explicitly selected source to this callback.
3. Each draft rule includes its ID, allow or deny outcome, Boolean conditions, an optional overridden rule ID, and quotations from the original source. The adapter converts unique verbatim quotations into exact offsets. The compiler checks shape, scope, source spans, and override structure. It produces a digest over the original source snapshot and normalized draft. Drafting has no publication side effects.

A source owner reviews the complete draft. In particular, the owner checks whether clauses and exceptions were omitted and whether cited text supports the proposed rule and its scope. Exact quotation and structural validity do not establish semantic coverage. To edit a draft, submit the revised rule list through the draft API with a callback that returns it, then review the new digest.

The ingestion module also provides **check_policy_draft** for reviewer-supplied witnesses. Each witness gives a scenario and an expected decision. The check reports mismatches without writing to the index. Supplying the same witnesses to **publish_policy** blocks publication before indexing if any witness fails. Witnesses test decision behavior. A reviewer still checks that the cited clause supports the meaning of each rule.

## Publish and index

Call **Appliance.publish_policy** with the reviewed draft and its exact approval digest. Drafting and publishing require administrative authority and complete access to the original source. An altered draft or a changed source snapshot requires a new review.

Publication writes one content-addressed VectorPrism chunk per rule. Each chunk includes the topic, original source, compiled rule, and its quoted evidence. A tenant-local approval registry records the complete immutable rule set and its effective interval. This manifest preserves the set of rules and their override links when vector ranking would return only some of them.

The ingestion module accepts optional **links** when drafting. Each link names the source rule, target rule, relationship, a retrieval weight in (0, 1], and an exact quote with source offsets. Approved links are covered by the draft digest. An **overrides** link must match the explicit override already declared on the source rule. A relation weight never adds or cancels decision precedence. **retrieve_policy_rules** starts with scoped VectorPrism hits and expands linked rules within the publication and a caller-supplied chunk budget. It also follows override links backward from a general rule to its exception. The policy evaluator continues to use the complete approved rule set.

Overlapping intervals are rejected. An administrator can supply the prior approval digest as **supersedes** to make an explicit cutover at the new start date. The older approval remains available for dates before the cutover. A failed index write rolls back registry changes. The same publication can be retried safely. A VectorPrism projection alone cannot activate a policy.

## Evaluate without a generative model

~~~text
Approved policy: returns
Source: store-policy
Effective on: 2026-07-15
Scenario:
the item is unused = true
the item is final sale = unknown
~~~

The existing public ask path selects the approved interval for the requested date, verifies the original source and index projection, loads the complete manifest, and calls the deterministic policy node. Its answer cites the original document. Approved and authored policy requests have separate entry points. An approved request with no valid publication returns insufficient evidence. Do not rely on embedding rank to choose an effective version or to validate an override.

The effective date selects the policy interval. The source snapshot selector selects the underlying source version. If the original source was replaced, an older approval requires its matching historical source snapshot. Quantitative and arbitrary-prose rule forms remain limited by the Boolean execution profile. [Policy execution profile](policy-rule-node-spec.md)

## Interface example

~~~python
from cpu_llm.policy_ingestion import llm_policy_extractor

draft = app.draft_policy(
    "store-policy", "returns", llm_policy_extractor(complete_json),
    effective_from="2026-07-01",
)
# Review the rule set and source quotes before supplying this digest.
publication = app.publish_policy(draft, approval_sha256=reviewed_digest)
~~~

Here **complete_json** is the caller's chosen LLM completion function. A caller may also supply an extractor that returns already structured rules and source offsets. Python handles authoring and publication in this implementation. The existing CLI and HTTP ask path can consume an approved policy.

## Live fixture

On a fictional two-clause store policy, local Qwen copied both source clauses and identified their override relationship, but omitted both conditions. We retained that draft, corrected the conditions in a separate reviewed draft, and stopped Qwen before publication. The reviewed version published two VectorPrism rule chunks and answered allow, deny and clarification requests with the original source receipts. This checks the ingestion and execution path on a reviewed fixture. The model draft illustrates why structural validation and verbatim citations still require semantic review.

## Real-policy pilot

The 24-case ConditionalQA subset supplied 14 Boolean rule cases fit for this extraction profile. Three cases required numeric rules and seven lacked an executable rule in the reviewed reference. To isolate rule extraction, Qwen received reviewer-selected passages, a vocabulary of fact names, and the question. It did not receive the fact values, reference predicate, or expected label. Runtime used reviewed case facts.

Verbatim-quotation drafting passed structural checks in **0 of 14** cases. A second pass using numbered source spans and constrained JSON passed structural checks in **12 of 14**. Ten of those 12 still disagreed with the reviewed decision table. Two matched the reference decision table and cited all reviewed passages collectively. Manual inspection found a missing citation on a denial in one draft and an unsupported denial in the other. After those two corrections, both were published in the benchmark namespace and CPU-LLM matched **2 of 2** reference decisions with Qwen stopped. This is a review-assisted execution result, with two published policies among 24 cases. [Verbatim draft receipts](../output/ai-discovery/policy-revisions/approved-ingestion-benchmark.json) · [Numbered-span drafts, edits and CPU results](../output/ai-discovery/policy-revisions/approved-ingestion-span-benchmark.json)

We retried the 12 rejected Boolean drafts with examples derived from the reviewed decisions. One matched the reference decision table, 10 still disagreed, and one failed structural validation. The matching draft incorrectly inferred an allowance from a clause that only establishes an exclusion. After a reviewer removed the unsupported allowance, a CPU-only live replay verified the denial when the exclusion applies and insufficient evidence when it does not apply or its applicability is unknown. This was a guided replay of inspected cases. It used the underlying ingestion module directly on the current checkout. [Repair and publication receipts](../output/ai-discovery/policy-revisions/approved-ingestion-repair-benchmark.json)

## Weighted retrieval comparison

We reused the 24 frozen cases and held the reviewed rules and case facts fixed. The raw documents lack approved clause-level links, so the test used provisional links built independently from their headings and shared terms. Those links served retrieval only. At a budget of up to ten chunks per case, weighted traversal recovered the early-retirement exclusion and a conditional permit clause. It matched **17/24**, compared with **15/24** from the original top five, **17/24** from unweighted neighbor expansion, **17/24** from direct top-ten VectorPrism retrieval, and **18/24** from the full-document control. Weighted traversal and direct top-ten each retrieved 204 chunks in total. This run does not establish an advantage for the heuristic links at that budget. [Benchmark runner](../output/ai-discovery/policy-revisions/benchmark_weighted_links.py) · [Per-case results](../output/ai-discovery/policy-revisions/weighted-policy-links-results.json)

## Phrase masks for retrieval

The internal query dictionary recognizes supported multiword verbs and records their exact character spans as phrase masks. A mask describes an expression such as **opt out of** or **hand over** without changing any facts in the request. Only a dictionary entry with a matching object and context can supply a retrieval hint. The first policy hint adds VAT registration cancellation vocabulary for **opt out of VAT**, with guards for negated or conditional wording and explicit pre-registration context. The unchanged query runs first. The variant adds candidates in the same source scope and snapshot.

In the frozen 24-case replay, three cases triggered a phrase mask and one triggered the action hint. It recovered the indexed cancellation clause and moved the weighted retrieval score from **17/24 to 18/24** without changing the reviewed rules or facts. No prior matched decision regressed. This is a targeted regression fix for the measured case. It does not measure generalization of the dictionary to unseen phrases or automatic policy rule extraction. [Phrase replay](../output/ai-discovery/policy-revisions/policy-phrase-mask-results.json)
### Combined retrieval regression

A fresh replay queried the live VectorPrism index for all 24 frozen cases and used the same reviewed rules and case facts at every stage. Top-five retrieval matched **15/24**, weighted expansion matched **17/24**, and adding the phrase dictionary matched **18/24**, the same score as the full-document control. The dictionary recovered the VAT cancellation evidence for `dev-204`. The local Qwen fallback ran on seven insufficient decisions and added zero matches. No previously matched case regressed.

The six remaining decisions were all insufficient:

- `dev-4` (expected no) requires facts about the sale date, the main residence, and any gain.
- `dev-28` (expected yes) needs to distinguish a new court appointment from a prohibited direct transfer.
- `dev-119` (expected no) needs the retrospective VAT refund rule for the purchase. The retrieved clauses cover exemptions and reduced rates.
- `dev-33` (expected yes) needs a rule about the duty to update a registration for a rental without a payment claim. The source describes how to update it.
- `dev-216` (expected no) needs guidance applicable to a gift shipped from the UK to South Africa. The rewrite identified the direction correctly and the indexed guidance covers imports into the UK.
- `dev-86` (expected yes) needs facts and rules for the compensation claim. The source supports using the offer letter to evidence terms.

This measures retrieval and decision replay with reviewed inputs. Automatic extraction from unfamiliar policy documents remains a separate experiment.

The proposed [CPU-first keyphrase fallback](cpu-first-keyphrase-fallback-spec.md) adds a local extraction stage for retrieval hints.

### Optional interpretation assistance

Configure `Appliance(policy_assistant=callback)` to suggest checks on unresolved approved-policy requests. The callback accepts a system prompt and a JSON string containing the policy topic, scenario, approved rule conditions and their cited excerpts, and unconfirmed fact names. Configure the callback with a provider authorized to receive that data. Its JSON reply supplies only `rule_ids` and `fact_requests`.

CPU-LLM bounds and validates both lists against the approved rules and unknown facts. It exposes valid suggestions under `policy.assistance` with status `unverified_suggestion`. The deterministic decision uses the full approved rule set and caller-supplied facts. The caller can confirm any missing fact and resubmit it through the ordinary scenario format. The callback is optional and completed decisions use CPU-LLM alone.

The proposed [bounded evidence recovery stage](evidence-recovery-spec.md) uses these suggestions alongside local context and retrieval checks.

### Verified partial policy answers

Call `app.evaluate_policy_claims({claim_id: approved_policy_request, ...}, caller=caller, as_of=as_of)`
with up to eight explicit reviewed-policy requests. Each request goes through PrismThinker's
policy evaluator. PrismShine checks the governing source excerpts before the response exposes
them as cited evidence. The response is `partial` when some claims yield verified decisions
and others remain unresolved. Each claim retains its own status, reasoning, and citations.

The caller supplies the claims and established scenario facts. Grammar Logic can guide that
decomposition, and automatic compilation from raw passages remains future work.

Use `app.answer_reviewed_blueprint(question, plans)` to route a question that remains
insufficient after recursive retrieval to reviewed claims. Each caller-configured plan
declares action and object aliases, claim ID, approved policy topic, source, effective
date, approval digest, allowed governing rule IDs, polarity, and an explicit `scope`
object. Scope constraints can specify actor, origin, destination, jurisdiction, or
timing. Supply an empty scope only when the reviewed plan has no additional
applicability constraints. A missing required constraint suppresses the match and
is recorded in `claim_matches`.

Optional assumptions are displayed alongside any supported answer. They cannot
bypass applicability checks. The actual governing rules must belong to the approved
publication and allowed rule IDs. A narrower supported claim leaves the original
question unresolved. Claim plans and rule semantics still require review.

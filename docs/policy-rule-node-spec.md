# Deterministic policy rule node

The policy rule node converts a bounded, authored policy section into Boolean rules, binds explicit case facts, and asks PrismThinker to check the predicates. Its output includes source spans, typed conditions, possible case assignments, and effective rule IDs. It uses the local source snapshot and requires no generative model.

## Request

Use the same message with Python Appliance.ask, the CLI, or HTTP /v1/ask.

~~~text
Policy: returns
Source: store-policy
Scenario:
within the return window = true
the item is final sale = unknown
~~~

**Source** names one indexed source slug. A scoped caller needs access to the complete source prefix because a caller with access to only one paragraph could miss an exception in another paragraph. Historical requests use the same snapshot selector as other evidence paths. Strict evidence mode keeps its literal-lookup contract. The policy route runs as a dedicated specialist before general prompt interpretation.

## Source profile

~~~text
Policy for returns:
Rule standard: Allow when within the return window.
Rule late: Deny when not within the return window.
Exception final-sale overrides standard: Deny when the item is final sale.
End policy.
~~~

A section starts with a **Policy for** heading and ends at **End policy.**, the next policy heading, or the end of the source. A rule names an ID, an **Allow** or **Deny** outcome, and either **always** or a **when** condition. An exception names its overridden rule explicitly. Conditions support Boolean fact names, prefix **not**, and conjunction and disjunction, with **and** binding more tightly than **or**. A rule may use **when all of:** or **when any of:** followed by one literal per bullet, including bullets in later chunks. A scenario binds exact condition names to true, false, or unknown. It can also supply a complete named literal on one line. Omitted facts stay unknown. Unrecognized clauses within a selected section fail closed because skipping them could omit an exception.

## Evaluation and receipts

Each supported clause compiles to a typed predicate. The policy evaluator checks it for each bounded Boolean assignment. In each assignment a matching exception suppresses the rule IDs below it in the explicit override chain. Duplicate IDs, unknown references, and cycles are invalid. Active rules of opposite polarity without a governing override produce a conflict. An uncovered assignment produces insufficient evidence. If every assignment is covered and the outcome changes with a missing fact, the reply identifies the fact that changes the outcome.

The receipt binds source ID, exact span, chunk digest, and snapshot time. Rule records carry their condition and override relationship. The branches record applicable and governing rules and their outcomes. An allow or deny result uses **derived_inference**. Other results distinguish clarification, conflict, unsupported format, missing evidence, and unavailable storage. These are questions about an indexed policy and have no action side effects.

The initial profile caps snapshots at 128 chunks and 64 KiB of source text, sections at 24 rules, and evaluation at six unknown Boolean facts. Free-form cross-references, temporal predicates within clauses, numeric thresholds, and mapping prose scenario paraphrases to differently named facts require additional grammar and evaluation coverage.

## Verification

Test the public request with scoped PostgreSQL ingestion and isolated fixture snapshots. Cover exact evidence offsets, lists crossing chunk boundaries, explicit overrides, irrelevant versus material unknowns, conflict, incomplete coverage, historical query forwarding, and strict evidence mode. Replay the existing 24-case resource separately. Report recognizable sections and executed decisions before reporting accuracy. The experiment with reviewed records remains a separate execution control.

The live PostgreSQL fixture produced allow, deny, and clarification outcomes with source receipts. The raw ConditionalQA archive scan found zero authored sections in this profile across 24 cases. That result measures profile coverage. A separate extraction step is needed to convert the archived prose into this representation and validate each conversion against the original clause.

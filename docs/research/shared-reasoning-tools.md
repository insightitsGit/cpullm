# Shared reasoning tools

Research branch only. Registry exposes logical, directional, metric, geometry, transform and constraints. ReasoningContext binds caller-authorized evidence, scope, snapshot, permitted tools and call count. Dispatcher accepts explicit proposals; router maps typed intents, not free text. No candidate is promoted automatically. Receipt replay is not independent semantic validation; metric entailed certificates have a separate verifier.

CI runs 48753591869 and 48753709395 succeeded, including bridge, registry, context, dispatcher and router tests. Run 48752857024 failed unresolved pronoun rejection, fixed in cadbfbd.

Existing execute_inference and attach_inference now accept internal reasoning_strategy='shared_goal'; default exhaustive unchanged. Research attachment still discovers targets with exhaustive closure, so this is reuse, not a discovery speedup. Existing pipeline callers do not yet opt in. New integration tests pending CI. Goal receipts use strategy-specific verification. No public API change.

Next: validate both integrations, audit downstream receipt consumers, expose trusted application configuration, integrate actual research callers, implement verified natural-language predicate bridge on disjoint development data, then frozen HotpotQA evaluation. Hard CPU/time/RSS budgets and independent semantic validation remain open.

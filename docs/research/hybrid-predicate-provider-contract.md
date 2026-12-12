# Hybrid predicate provider contract

Decision: CPU-first, not CPU-only. LLMs are optional candidate providers, not evidence authorities. The engine must operate without network, GPU, credentials or an LLM.

## Provider modes
- offline: local Python rules, optional locally installed dependency parser and local VectorPrism; never invoke remote providers.
- hybrid: run local extraction, optionally augment unresolved candidates with a configured LLM.
- llm_assisted: explicitly configured LLM candidate extraction, with local fallback.

All modes share a normalized candidate contract: subject, relation, object, polarity, qualifiers, exact source IDs and spans, provider identity/version, and unverified status. No provider may write verified predicates directly. Source replay and semantic validation are distinct. Unknown relations remain retrieval-only until supported by registered rules.

## Fallback
Missing credentials, unavailable model, timeout, malformed output, provider exception or disabled provider must preserve local results and expose a structured degradation reason. Local Python rules are the minimum dependency fallback; optional parser/model assets must be preinstalled for offline use. No implicit model download or network access in offline mode. Never silently retry remotely. Conflicting candidates remain unresolved. No unsupported assertion is promoted.

## Acceptance
Test offline operation with network denied; provider absent; provider timeout; malformed output; unsupported claims; provenance tampering; scoped evidence; deterministic local replay. Compare rules, parser, parser+predicate KB, VectorPrism augmentation and LLM augmentation on disjoint development data and frozen held-out cases. Report precision, recall, abstention, answer accuracy, latency and provider availability. Distinguish deterministic reasoning from probabilistic extraction. Provider calls require explicit configuration and authorized data disclosure.

This document records the architectural decision; provider implementation and experiments remain pending.

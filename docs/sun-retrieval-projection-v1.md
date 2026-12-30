# SUN retrieval projection v1

Status: Phase 1 contract and pure projection implementation. Shadow/read-only only; not wired into the live pipeline.

## Contract

Module: cpu_llm.sun_retrieval_projection

Public function: project_semantic_request(semantic_request, resolved_request, prompt_intent)

Output schema: sun-retrieval-projection-v1

The function is deterministic and has no retrieval, database, model, network, filesystem, index, graph, or pipeline dependencies. It requires a validated SemanticRequest, verifies its source hash against the exact resolved request, and consumes the existing prompt-intent-v1 result.

## Conservative projection rules

- A relation target is emitted only when the existing prompt-intent parser supplies a supported predicate, subject direction, explicit subject, and explicit object.
- Relation cue words and capitalized-phrase mentions in the SUN IR never independently create a target.
- Negated, conditional, exception-bearing, temporal, unresolved, compound, non-deterministic, or unsupported requests abstain.
- Unsupported or incomplete prompt-intent relations abstain.
- A ready target retains task identity and extraction provenance.
- The deterministic query variant is built only from the four explicit prompt_intent.requested fields and records those fields as provenance.
- The projection contains no ACL, tenant, time-validity, guard, permission, database predicate, execution authorization, or write authority.

## Current limitations

The current prompt_intent.requested parser only provides complete subject/object pairs for a narrow subset of forms. Many ordinary relation questions intentionally abstain because one argument is unknown or because the parser only identifies the requested entity. This is a safe limitation, not a reason to synthesize missing arguments. Expanding relation coverage requires a separately specified and tested semantic binding layer.

## Integration boundary

This phase does not change _retrieve(), app.ask(), graph flags, retrieval candidates, source filtering, response content, or persistent state. Offline retrieval simulation is a later phase and must use existing scoped retrieval APIs with trusted caller/time constraints.

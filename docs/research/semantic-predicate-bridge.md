# Semantic predicate bridge (research only)

Baseline: run 48743094434, 100 questions, 244 annotated support sentences, 47 graph facts and 3 inference predicates originating from support sentences. This is coverage, not correctness.

## Phase 1: audit
Inspect a fixed first 12 cases in frozen manifest order, including misses. Record source spans, candidate subject/relation/object, required relation, ambiguity, negation, temporal qualifiers, and whether a candidate actually supports the question. Gold answers and support labels are evaluation-only. Do not tune on these 100 held-out cases; use disjoint development cases for implementation.

## Phase 2: candidate bridge
Separate candidate generation from verified assertion. Preserve original source IDs, spans, hashes, entity mentions, polarity, scope and qualifiers. Never equate is_a with subclass_of or member_of without explicit evidence. VectorPrism may nominate candidates but similarity is not entailment. Unsupported relations remain retrieval edges, not inference facts. Start with explicit narrow patterns chosen after audit; no production integration.

## Phase 3: verification
Independent source replay and adversarial tests for negation, ambiguous names, coordination, temporal scope and unsupported paraphrases. Measure precision on manually labeled development examples, coverage and complete evidence recall on frozen evaluation, answer accuracy and abstention separately. Compare unchanged extractors with bridge under identical dataset hash and case IDs. Record all failures and latency. No claims of improved reasoning until measured.

## Status
Audit instrumentation committed; CI validation pending. Existing reasoning engine unchanged.

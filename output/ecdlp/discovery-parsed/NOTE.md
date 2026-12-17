# ECDLP full-KB discovery audit + Tier-1 extraction fix — honest result

Namespace `ecdlp_full` (1311 docs / 3038 chunks, validation grade B, 98.7% clean). Three specialist routes
were run over the full KB and then **manually audited** (not trusted by status flag). Receipts:

- `output/ecdlp/discovery-full/`  — screened Frontier -> Deepen -> abductive bridge (regex extractor).
- `output/ecdlp/synthesis-full/`  — Discovery Synthesis (Frontier + Invention + 18-node panel), novelty/promotion.
- `output/ecdlp/discovery-parsed/` — the same Frontier run after the Tier-1 extraction fix (this folder).

## Finding: no valuable hypotheses, and the bottleneck is relation extraction (not the reasoner)

Every route produced only unverified recombinations: Frontier leads were `needs_review` (a few `testable` deeper
in the lists, all tautologies or word-collisions on inspection); every abductive bridge returned `NO_GAP`;
Synthesis `promotion=blocked` on all, with `novelty.value=1.0` meaning only "this exact string is absent from the
corpus" (lexical check, paraphrases not detected, external not assessed) — not real novelty.

Manual read of the actual citation quotes showed the mechanism: Frontier/Synthesis compose pairs of extracted
`subject -relation-> object` edges that share a surface token. The whole run rested on ~65 edges, many of them
sentence fragments or paper titles, joined by **polysemous hub tokens** (`protocols`, `security`, `curves`,
`count`). The canonical bad hypothesis chains "ECDLP -constrains-> protocols" (crypto) with
"protocols -constrains-> long-lived data streams" (IoT) — a valid transitive step over two *different* concepts
the extractor flattened to the same string `"protocols"`. Garbage-in: the reasoning is correct; the nodes are wrong.

## Tier 1 (done): turn on the dependency parser

The engine already has a dependency-parse extractor; it had silently fallen back to a regex extractor because no
spaCy model was installed (`frontier.parser()` prefers `en_core_web_lg` then `en_core_web_sm`). Installing
`en_core_web_sm` switched edge origin `frontier_lexicon` -> `dependency_parse`. Before vs after, same KB:

| metric | regex (discovery-full) | parsed (discovery-parsed) |
|---|---|---|
| fragment/junk entities | 25 of 119 (21%) | 6 of 95 (6%) |
| candidates generated | 7244 | 3943 |
| abductive pass rate | 18% | 56% |

Fragments (`"T-"`, `"reducing T-"`, `"existing generic constructions focus on asymptotic"`) are gone; entities are
clean noun phrases; signal-to-noise is ~3x better. **But** the polysemous-hub collisions remain — the top
hypothesis is still the crypto/IoT `"protocols"` merge — so still no valuable cryptanalytic hypothesis, promotion
still blocked, bridges still NO_GAP. That is the Tier-2 problem (entity disambiguation of hub tokens).

## Bottom line

This engine surfaces and reasons over literature claims with citations; it did not and will not invent new ECDLP
cryptanalysis, and will not break real 256-bit curves. Tier 1 measurably raised extraction quality; coherent
on-topic hypotheses need Tier 2 (hub-entity disambiguation) and ultimately cleaner typed input.

# SUN language-to-logic gap and reuse plan (2026-12-20)

Research assessment only; this does not relax compiler admission or change
answer semantics. In the successful resonance CI run 50534793570, the six
historical misses had 17/22 annotated evidence chunks (previously 14/22),
yet all 24 independent natural-language goals failed compilation.

Existing reusable nodes:
- `query_dictionary.py` and `data/query-lexicon.json` (v3): seven term
  entries, 58 phrase masks, seven expression forms, one retrieval hint.
  Recognizes hand over, take over, claim back, pay back and others. Already
  used in prompt intent; masks and variants are advisory, guarded for scope.
- `prismlexicon.py`: contextual sense/POS rules and protected spans for
  deterministic reply vocabulary adaptation. Reuse its sense-rule design,
  not its output rewriter as a query compiler.
- `references.py`: optional CPU coreference backends, unique antecedent and
  scope checks; request-local identities, no global person assumptions.
- `semantic_query_graph.py`: dependency frames and observed spans;
  `semantic_root_profile.py` and foundation resolve candidate relations.
- `logical_compiler.py` and `logical_binding.py`: existing conservative
  typed atom, rule, premise and independent verification mechanisms.

Examples (illustrative intermediate representations, not legal conclusions):
- "Can my mother claim back the VAT?" -> REF mother of speaker;
  EVENT request_refund(mother, VAT); modality permission/eligibility remains
  unresolved until contextual evidence identifies it. Do not equate payer
  with beneficiary. Preserve original spans.
- "Will I pay capital gains tax if I sell my current home?" -> IF
  sell(speaker,current_home) THEN QUERY obligation(pay(speaker,tax)).
  Hypothetical sale must not be asserted; distinguish future prediction
  from legal obligation.
- "Can I use the email as evidence and obtain compensation?" -> two goals:
  permitted(use_as_evidence(speaker,email)), eligible(compensation(speaker)).
  Neither goal implies the other. Preserve conjunction and separate evidence.
- "I want to pass responsibility to my brother. Is this allowed?" -> resolve
  'this' to the proposed transfer event, not to an arbitrary nearby entity;
  identify transferor, recipient, role and authorization. Intent is not fact.

Proposed next work: sense-aware phrase masks at both ingest and query
interpretation, scoped reference binding, dependency frame role completion
and explicit conditional/compound/modal IR; independently verified safe
normalizations only. Preserve negation, time, quantifiers, participants,
conditions and provenance. Unresolved ambiguity must remain non-executable.
Use existing compiler/checker and identical source replay, not an unrestricted
LLM rewrite. Validate independently annotated goal structures before allowing
any previously blocked construction to establish a candidate proof.

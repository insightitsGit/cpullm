# SUN executable relation extension v0.1

Baseline: run 35, commit 57ad363: 24/24 paired responses unchanged, zero
independent executable goals, 0/61 compiled scenario clause observations,
1/1095 compiled source clause observations. Source counts are request-level
observations, not unique clauses. Keep all relation/deep logging enabled.

## Scope

Opt-in CPU_LLM_SUN_RELATION_COMPILER=1 with CPU_LLM_LOGICAL_COMPILER=1.
The same flag is used during source ingestion and independent compiler replay;
default off, disabled for legacy controlled replays. No model or node replacement.

1. Action roles: an explicit modal action may use a typed object description
   (indefinite a/an or bare kind). Store as a distinct @target:v1 value, never
   as an individual or an inferred existence fact. No aliases between bare and
   indefinite descriptions. Preserve verb-level prepositions as exact role
   bundles and one explicitly attached nominal preposition as a nested target
   role. Directional from still needs a destination. Do not equate attachment,
   modality, participant or direction. No embedded event invented.
2. Explicit universal modal rule (Every class ...) and reader-addressed rule
   (If you are a class, you ... / You ... if you are a class): bind only the
   source subject, requiring exact positive type membership in A for an
   unconditional result. Unknown type is a hypothetical condition, not fact.
   Unguarded you, some, ambiguous class boundaries, exceptions and unsupported
   roles continue to block. Existing rule instantiation and deductive proof
   checker remain authoritative.
3. Conjunction: optional fallback splits two to four explicit, independent,
   positive asserted clauses with no disjunction, conditional, modal,
   negation or shared subject. All leaves must compile or none are admitted.
   A keeps leaf offsets; B retains the entire original source sentence for
   each generated rule, with exact hash and offsets. Independent Wisdom
   replay uses the same compile_rules constructor. No partial fact admission.
4. Question context: only an explicit fully compilable declarative prefix
   followed by a separate complete polar question is eligible. Prefix facts
   are user-supplied question_context assumptions, not B; do not infer
   coreference or discard earlier questions or unsupported clauses.
5. Sentence boundaries: trim parser trailing/leading whitespace while retaining
   exact offsets. Split the coarse boundary/budget rejection into missing
   terminal period, size budget and reserved identifier. Missing-period
   fragments, headings and unfinished lists remain blocked for proof;
   parent/sibling section scope remains a separate validation requirement.

The shared A/B contract remains non-authoritative. Existing compiler receives
exact original text and independently reconstructs executable relations.
Proof completeness, source scopes, guard checks, original response gate and
PrismResonance budgets are unchanged. Additional compilation attempts are
bounded; measure actual native timing separately. No benchmark-specific labels
or text patterns, no global knowledge writes at retrieval.

## Tests and acceptance

CPU controls: class guard, unknown type conditional, explicit universal versus
some/unguarded you, conjunction full provenance, negation/disjunction rejection,
question context versus multiple questions, modal target identity/attachment,
missing-period refusal, and independent Wisdom replay. A separate native test
uses the installed dependency model to prove a class-target modal rule.

Run the same 24 cases with relation logs. Compare compiled goal counts,
scenario clauses, B source observations, proof admission, source scope
completeness, retrieval coverage and original response equality. Positive
compilation does not imply a correct answer; do not promote raw candidates.

Remaining: general pronoun/possessive identity, unrestricted quantified
subjects, embedded purpose/relative clauses, source list parent-scope replay,
complex conditional antecedents, permission versus possibility, and multi-goal
proof over complex discourse. Do not remove constraints to inflate coverage.

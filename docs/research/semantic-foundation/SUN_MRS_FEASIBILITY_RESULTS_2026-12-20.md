# SUN MRS feasibility: first measured result

Run [50635591501](https://github.com/insightitsGit/cpullm/actions/runs/50635591501),
commit ff24412486dfac453672a5818ad1e5c733dcbd3a; job 156243980233 succeeded.
Receipt artifact 17369159135 (ZIP SHA256
4f11182f554800876e3f779bb581347b11feb56773991705b9743634b9fe3020).
Evidence below is from the actual job logs and the downloaded receipt JSON.

| Cohort | Complete fields | Parsed sentences | Readings | Well formed |
| --- | ---: | ---: | ---: | ---: |
| Question | 23/24 (95.8%) | 25/26 | 70 | 70 |
| Scenario | 20/24 (83.3%) | 55/59 | 164 | 160 |
| Annotated B | 14/22 (63.6%) | 20/28 | 55 | 54 |
| Synthetic controls | 10/10 | 10/10 | 28 | not aggregated here |

20/24 complete paired A cases. 22/22 distinct gold passages matched exact cleaned
source contents. 100/113 raw A/B sentences yielded readings. 284/289 reported
raw A/B readings structurally well formed. Sum of per-process wall times across
raw A/B sentences: 61.382 seconds (startup included; not an online latency benchmark).
Both provisional field-coverage gates (70% questions, 60% B) pass, but B only
narrowly. No proof admissions and no executable goal or semantic accuracy scoring.

## Historical miss breakdown

| Case | Question parsed | Scenario parsed | B complete |
| --- | --- | --- | ---: |
| dev-4 | yes | no | 2/2 |
| dev-28 | yes | yes | 3/6 |
| dev-119 | yes | no | 2/3 |
| dev-33 | yes | yes | 3/6 |
| dev-216 | yes | no | 0/1 |
| dev-86 | no | no | 4/4 |

## Failure audit

All 13 nonparsed sentences have exit status 255, but receipt stderr reveals
nine RAM-limit events (1 question, 2 scenario, 6 B), not infrastructure crashes.
Four returned zero readings without memory-limit messages (2 scenario, 2 B).
Examples: dev-119 scenario contains "he disability", dev-216 scenario contains
"gift percel"; dev-28 B ends in stranded "for", and dev-33 B is a list header
ending in a colon. These are candidates for lexical normalization, syntax coverage
or fragment handling, not confirmed root causes. Do not silently rewrite text.
The original generic status process_error should be refined into resource_limit,
no_parse and true process/system error in a later controlled revision.

## Structural control observations (first reading, not full adjudication)

- "The glass can break" has modal _can_v_modal with a handle to _break_v_1;
  "cannot" adds neg over the modal. No physical occurrence is proved.
- "You are not required to apply" has a negation handle to _require_v_of,
  which has a handle to _apply_v_1. "You are required not to apply" instead
  has _require_v_of with a handle to negation, which has a handle to application.
  This is concrete scope evidence, not a fully validated deontic logic mapping.
- If versus only if adds _only_x_deg on the conditional event; unless has
  _unless_p_1. A translator must preserve direction and not infer converse.
- France/Spain reversal swaps named entity arguments attached to from/to
  predicates. **All three returned readings use _from_p_time** for the from
  relation and attach it to the parcel variable, not unambiguously to the
  sending-event variable. This is a potential sense/type/attachment mismatch;
  no geographic proof should be admitted from these readings. Inspect the
  ERG semantic inventory and validate with existing typed relation grounding.
- Five raw readings fail PyDelphin's structural well-formedness check. Parsing
  and structural validity are separate from semantic accuracy.

## Recommendation

Proceed with an offline independent semantic annotation and scope/role audit
before STIR integration. Replay only the 9 memory-limited sentences at a separately
measured resource budget (do not change original metrics); investigate 4 zero-reading
sentences with reversible PrismLexicon normalization/fragment strategies in a
separate experimental cohort, preserving raw forms. Review all 24 A goals and
22 B passages for structural accuracy and reject the wrong or ambiguous roles.
Do not promote this parser, assume the 23 questions are answered correctly, choose
parses using expected outcomes or generate evidence from Group A. The existing
18 nodes and PrismResonance remain the execution and retrieval infrastructure.

Latest engine regression job 156243980563: 190 passed, 1 skipped, 676 subtests
passed. Native replay was still running when this result note was prepared.
No production source files changed in the parser experiment.

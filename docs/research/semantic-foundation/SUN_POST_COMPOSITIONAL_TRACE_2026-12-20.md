# SUN compositional replay: next role-binding increment

Evidence: GitHub Actions run 50540193981, commit ec5bccdb9bf74e4b5b530cb8b009eb3c011e5bae. Original public response contracts unchanged 24/24; 147 regression tests and 647 subtests passed (one skipped). The native raw benchmark reports unresolved goals 24/24, 210 additional source chunks across 22 cases, no verified raw hop. These are not the archived 18/24 annotation scores.

| Historical miss | First blocker | New source chunks | Next work |
|---|---|---:|---|
| dev-4 | scope/coordination | 9 | conditional/alternative tree, no flattening |
| dev-28 | multiple sentences | 11 | discourse / event-reference binding |
| dev-119 | possessive subject | 6 | explicit identity binder, no guessing |
| dev-33 | modal unbound action | 7 | expose actor vs action rejection, typed roles |
| dev-216 | modal unbound action | 12 | preserve source/destination roles, modal scope |
| dev-86 | scope/coordination | 10 | bound compound predicates and list scope |

## Next implementation

Reuse the actual dependency compiler for an explicit modal subject and action, including PROPN and nominal predicate collisions. Admit only complete directional pairs (from + to/into), unique role endpoints, explicit direct object, exact dependency coverage. Encode those roles as a canonical versioned object identity in the existing five-field atom; no orientation inference, no equivalence between `to` and `into`, no spatial RCC-8 region invention. All such atoms remain exact-only in the existing deductive and nonmonotonic proof verifier; no new engine. The compositional coverage node remains diagnostic. Keep ambiguity, incomplete source scope, raw context and original API gates closed. No fallback from a rejected real dependency parse to a looser string grammar. In CPU-only controlled mode without a parser, retain the previous exact grammar.

Native controls: source/query parity with explicit direction, reversed endpoints fail verification, unknown pronouns remain rejected. Unit controls: parser rejection cannot fall through to a weaker grammar; rejection reports actor or action separately. Keep the existing flag default off. Run paired original response regression and inspect all six trace blockers again. This increment does not claim that generic actors, possessive references or the raw benchmark are solved.

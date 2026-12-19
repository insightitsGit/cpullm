# SUN compositional language compiler and source scope — design v0.1

Approved direction: improve the existing CPU-LLM nodes, never replace the
engine. See SUN_Q4_Q216_FAILURE_AUDIT_2026-12-20.md for verified logs and
the 17/22 annotated evidence baseline. This is a staged research design,
not permission to weaken source, tenant, answer or proof gates.

## Gap inventory and solutions

| Gap (observed) | Design | First release and remaining gate |
|---|---|---|
| Future and nested modality rejected (will pay / will need to pay / may have to) | shared ordered operator representation, preserve tense and action | bounded explicit modal surfaces; exact-match atoms only when actor and full action compile; ambiguous standalone can/may remain unresolved |
| Negation attaches to wrong subject or action in qualified source extraction | separate NOT(necessity) from necessity(NOT action); preserve operator order with exact text | use shared modal scanner in qualified extraction; never mark advisory records executable |
| Possessives and named apposition, pronouns and event deixis blocked | request/rule-local identity and typed ownership candidates, source spans, reference adapters | annotate explicit possessives and actor roles; no invented identity or conflation; proof binding requires unambiguous resolution |
| Embedded complements (need to pay), prepositional roles, direction mismatch | preserve controlled complement and observed role spans; source domain and ordered origin/destination | full-action compiler accepts only complete covered roles; record direction candidates, never infer reverse or lack of obligation from wrong-direction source |
| IF/WHEN/UNLESS, compound goals and blocked scenario intent | explicit syntax tree with hypothetical/temporal/exception/intent distinctions; existing logical checker | supported explicit IF source rules and complete conjuncts retain original checker; nested, temporal and unresolved hypothetical goals remain blocked |
| Source sentence boundaries / heading lists | retrieve authorized immediate following paragraphs after colon introducer, retain ordered span provenance, do not assert list membership | bounded current-version sibling hydration, no implicit rule; source sequence completion and typed list semantics still require proof |
| Generic policy 'you' and source rule rejection | repeat original exact-source compilation with explicit rule-local binders only | no naked 'you' to universal transformation; explicit controlled class binder remains required |
| Source compiler replay missing after uncompiled goal | retain source-IR metrics independent of goal; original proof replay only with executable goal & all assumptions supported | report modal/role/scope structure counts, blocked reasons; do not unlock verifier by inventing missing atoms |
| Protected clarification/API admission | trace original route and preserve original contract; explicit independently reviewed routing change later | keep existing protected gate (no promotion), independent diagnostic only |
| Foundation lexical drift / budget | prioritize scoped phrase and missing-premise targets; retain context with resonance | existing contextual hops + new section hydration capped, no new unbounded search |
| Benchmark annotations not sufficient for legal conclusion | exact source proof, direction, time and conditions, abstain when unsupported | archived annotation coverage reported separately from verified accuracy |

## Shared implementation

1. A versioned compositional IR consumes original source/query spans and
   existing dependency frames. Operators are outer-to-inner. E.g.
   FUTURE(NOT(NECESSITY(action))) differs from NECESSITY(NOT(action));
   POSSIBLE(NECESSITY(action)) differs from PERMISSION(action).
2. Same scanner at ingestion and query interpretation. Store the source IR
   in the existing knowledge graph payload; only current, authorized hashes
   enter the SUN candidate receipt. No new index or vector encoding.
3. For an explicit supported modal surface and fully admitted action/actor,
   the existing five-field atom contract can represent exact operator
   semantics as a versioned modality string plus outer negation bit. Inner
   negation stays within the modality; no modal inference or duality laws.
   Existing proof engine can only match identical atoms and exact outer
   negation. An unsupported modal is not converted into asserted fact.
4. Conditional/temporal, identity and directional observations stay advisory
   until their respective binders are independently tested. Section neighbors
   are candidate evidence only. Existing source replay and incomplete-scope
   gate remain authoritative. No auto-promotion.
5. Research flag CPU_LLM_COMPOSITIONAL_COMPILER=1, default off. Same flag at
   ingestion and replay; new sidecars require reingest or exact replay
   mismatch abstains. Existing ordinary defaults, response ownership,
   VectorPrism, PrismResonance, relational datasets and reasoning nodes intact.

## Validation

Test exact operator order and modal negation with independent authored
statements, query/source parity, typed complete modal actions, unsupported
references, quote/conditional scope, direction, neighbor ACL/current ID,
row budgets, and source hash replay. Run existing baseline regressions
without the feature, native with the feature and compare the full 24 cases.
Report leaf compilation, source rule counts and exact proof controls
separately. A passing control does not demonstrate new benchmark accuracy.

## Existing 18-node orchestration

Reuse the registered nodes, with explicit prerequisites, and never synthesize
a possible world, probability, spatial region, temporal interval or confidence
just to activate one. Modal and temporal are exercised in authored native
controls with actual typed world/interval inputs. In raw language interpretation,
the compositional node reports *compiled leaf coverage*, not truth; deductive
and nonmonotonic remain in the existing proof/checker pipeline. Causal and
analogical remain in existing dynamic chain review. The language-plan receipt
exposes the actual 18-node registry and gated inputs for the remaining nodes:
fuzzy (membership), probabilistic (calibration), inductive (observations),
abductive (competing hypotheses), counterfactual (intervention model),
rough-set (universe/equivalence), evidential (mass assignments), case-based
(comparable cases), argumentation (attack edges), modal (world truth),
temporal (intervals/trace), spatial (region sets), possibilistic (distribution).
Directional roles are ordered textual roles, not RCC-8 region sets.

## First implementation boundary

Implemented shared typed modal parsing (including exact operator atoms for
role-complete supported actions), source IR sidecar, source qualified polarity
correction, direction and possessive candidates and bounded initial colon-list
sibling discovery. The old default is off. Existing full-rule replay remains
unchanged; no source text or answer is inferred from adjacency. The original
protected clarification gate, generic actor binding, full possessive/coreference
resolution, temporal/exception calculus, and list-rule admission still need
distinct implementation/validation. They are documented, not claimed solved.

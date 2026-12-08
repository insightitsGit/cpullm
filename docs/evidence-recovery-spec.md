# Bounded evidence recovery

Status — Initial implementation. The specification below also describes follow-on work.

Enable the initial implementation with `app.ask(question, recovery={})`. Supply
`timezone` as an IANA identifier and `location` as a declared place when available.
The library accepts these as caller inputs. Browser collection is handled by the
calling application. Set `model: true` to use the configured `query_rewriter`
for bounded phrase or evidence-search hints, or the configured `policy_assistant`
for reviewed policy clarification. `rounds` sets the check budget from 1 to 10.
Ordinary retrieval records retry outcomes under `evidence_recovery`. Approved policy
requests can resolve an explicit `Effective on: today` using the declared timezone
and continue through the existing deterministic evaluator.

Set `trace: true` to include `evidence_recovery.steps` in the response. Each entry
records the check, whether the hint was used, the retry outcome, audit status,
citation IDs, and timing. Trace hints can contain question text or declared context.
Traces are returned to the caller and are not written to server logs by this stage.

The initial retry path preserves the original request and passes one alternate
hint per retry. It reuses the request's explicit snapshot when supplied. Full
cross-round candidate accumulation, automatic browser
collection, and partial-answer composition are follow-on work.

Install the optional `cpu-llm[keyphrases]` extra to enable the local YAKE check.
It ranks phrases in the question before trying dictionary meanings or a model.
The step is skipped when YAKE is unavailable. Its output is a search hint and
the original case remains the decision input.

Enable the separate independent-keyphrase retry with
`app.ask(question, recovery={"keyphrase_connections": True, "trace": True})`.
After the existing recovery checks, if budget remains, it searches up to five
keyphrases independently within the existing scope and snapshot. It merges
ranked candidates under the retrieval budget and evaluates their evidence against
the original question. A term appearing in a chunk is a retrieval signal.
The engine still has to verify that the passage supports the requested connection.

Set `evidence_refinement: true` alongside `model: true` to add a recursive,
evidence-informed retry. The configured model sees the original question, a
bounded set of retrieved excerpts with IDs, and previous searches. It proposes
one search for a remaining gap. CPU-LLM reruns the original question in scope
with that hint. Refinement continues only while new chunks arrive and the
shared budget permits it. Trace mode records the input and new chunk IDs.

Select the separate recursive node with `recovery={"recursive": True, "trace": True}`.
The node first searches extracted keyphrases independently and runs the original
question with the returned evidence. It then builds a new retrieval prompt from
returned passages and reruns CPU-LLM on the original question. YAKE provides local
phrase proposals. With `model: true`, the configured model can propose the next
retrieval prompt. The node stops on a verified answer, no new evidence or prompt,
or the configured budget. The earlier recovery path remains available without
the `recursive` flag.

The Grammar Logic Node builds a blueprint for supported modal questions using
dictionary action phrases or existing dependency annotations. It keeps the
subject, action, object and exact scenario event mentions separate from retrieved
evidence. It uses the action and object to guide the next search and records
candidate chunk IDs by field in the recursive trace. Candidate links indicate
phrase overlap. Verified decisions still require the usual evidence checks.

When an optional reference backend is configured, the blueprint can retain
entity-binding candidates across sentences in the current question and scenario.
It verifies character offsets against the original text. An explicit intent
followed by “is this allowed?” records an action reference independently of
the entity backend. These bindings do not create policy facts or establish scope.

Call `app.prepare_expanded_policy_prompt(question, plans=plans)` to assemble a
reasoning prompt from a scoped retrieval or reviewed-claim run. The optional
plans use the reviewed-claim path. The returned JSON-compatible payload holds
the original request, grammar and reference bindings, bounded excerpts from
initial and recursive retrieval, reviewed checks, and reported unknowns.
The method also renders the payload as text and makes no additional model call.

Call `await app.deliberate_policy_prompt(question, plans=plans)` to pass the
expanded prompt to PrismCognition in offline mode. The returned artifact is
unverified planning metadata. Raw retrieved passages are supplied as context,
without registering them as verified claim-level judgments. This path leaves
all existing policy decisions and citations unchanged.

Call `await app.suggest_policy_fallback(question, complete, cognition=False)`
to prepare the same payload and optionally ask a caller-configured LLM for an
interpretation when the result remains insufficient or partial. Set
`cognition=True` to add offline planning notes first. The callback must be
authorized to receive the scoped passages. CPU-LLM validates the proposal
shape and citation IDs and returns it as unverified. The model proposal does
not become a policy decision.

If the expanded result is partial and still has an evidence gap after the LLM
proposal, the fallback entry point tries one dense-vector search. It subtracts
the first verified excerpt's dense embedding and adds the open claim's search
embedding. The retry searches the same authorized scope and evaluates the
original question. A new result replaces the partial only if CPU-LLM verifies a
full answer or verifies additional reviewed claims. Missing facts do not
trigger vector search.

Pass `complete=None` to disable the LLM without disabling vector retrieval.
The vector search runs directly within the same caller scope and snapshot.
If it finds new passages, CPU-LLM and the reviewed-claim evaluator can check
them independently. A clarification in the ordinary request parser does not
prevent the retrieved passages from reaching the reviewed claims.

Select `app.ask(question, recovery={"staged": True})` to run the recovery
subgraph after an insufficient ordinary answer. ChorusGraph runs the local
recovery checks, a first recursive pass, prompt expansion, and a second
recursive pass seeded by the expanded payload. Both recursive passes evaluate
the original question and share retained hits. Each pass has the configured
round limit. The graph exits early when the result is no longer insufficient.
`suggest_policy_fallback` uses this path before building the final expanded
payload and calling its optional LLM. Neither recursive pass uses the LLM.

Pass `reviewed_plans` inside staged recovery to evaluate approved claims with
PrismThinker immediately after the first expansion. A supported claim must cite
governing evidence present in that expanded payload. The second recursive pass
can seek additional evidence while the graph retains an already verified partial.
If the first logic evaluation returns a partial, the graph expands the request
again before the second pass. The expanded payload carries the verified
statement, assumptions, citations, and open claims. The second pass still
evaluates the original question and targets only unresolved evidence gaps.
When reviewed logic identifies open claims, the second pass searches each distinct
evidence gap using its plan's optional `search_hint` or reviewed topic. A missing
case fact remains a clarification item. Every retry checks the original question,
and a search that adds nothing can still be followed by a different open claim.
The `boolean_branches` node in the staged graph records evaluator witnesses for
decisive unknowns. Each witness pair holds the other facts constant and shows the
opposite decisions. The fallback trace uses those results to distinguish user
clarifications from evidence searches.

Reviewed claim plans can declare a universal quantifier. Limited plans do not
match explicit universal questions. This check is conservative and uses the
parsed subject and object rather than attempting general first-order reasoning.

The fallback accepts optional `action_statistics` by claim ID with measured
`successes`, `trials`, and caller-supplied `benefit` and `cost`. A Beta(1, 1)
prior yields a smoothed success estimate used only to order recovery actions.
Missing measurements leave the baseline ordering intact. This estimate is
about the recovery action and does not measure whether a policy claim is true.

The `typed_rule_links` stage follows approved `requires`, `overrides`,
`has_exception`, and `applies_to` links under the source authorization and
bound publication. Exact excerpts from linked rules can reach the next
evaluation. Link rank and structural analogy do not prove applicability.

Reviewed claim replies include `policy_gaps`. Case-fact gaps carry exact fact
names and clarification questions. Evidence gaps carry the reviewed search hint
and the reason the claim remained unresolved. Use
`app.resume_policy_gap(question, plans, {"claim-id": {"requested fact": True}})`
to resume with explicit Boolean answers. CPU-LLM rechecks the reviewed plan and
accepts only facts the evaluator currently requests. Approved publication and
citation checks still apply. The resolver does not browse for new sources.

After recovery the `clarify` node selects one question whose Boolean branches
show different outcomes. Reviewed plans can provide a natural-language
`fact_questions` mapping keyed by exact fact name. If a rule is missing,
the node returns `needs_policy_evidence` instead of asking an unrelated
personal question. The response retains any verified partial answer, and
the selected question is available under `policy_clarification`.

Inspect `staged_recovery.stages` for normal-answer, recovery, expansion, and
recursive-pass status, timing, and chunk IDs. Recursive records retain their
query and stop reason. The fallback entry point returns the same trace followed
by optional reviewed-claim checks, final expansion, and LLM fallback status.

The rule parser also handles pronoun-led modal and auxiliary questions, questions
after a scenario, and explicit intent followed by an “is this allowed?” question.
Recursive passes retain up to ten earlier scoped hits and allow new candidates
within a fifteen-hit combined cap.

## Trigger and budget

Start recovery when a completed CPU-LLM request returns `insufficient_evidence`. Use the existing policy trace to identify a missing passage, unresolved condition, ambiguous action, or source-scope mismatch. Apply the same approach to other evidence routes as their traces can identify actionable gaps. A denied request, an unavailable source, or an intentional exact-lookup refusal retains its existing handling.

Allow five recovery rounds by default and up to ten when configured. A round identifies a gap, collects a candidate input, validates it, and reruns CPU-LLM if the validated input changes the evaluation. Stop on a verified result, repeated state, exhausted scope or budget, or when only the user can supply the missing fact. Include elapsed time and model-call limits in the same budget.

## Recovery checks

1. **Time and dates.** For relative wording such as “today,” use an explicit request timezone or declared browser timezone with a trusted clock. Keep request time, event time, policy effective date, and retrieval snapshot separate. A browser clock cannot establish when a sale happened.
2. **Location.** Prefer the location explicitly stated for the relevant person, property, or transaction. If the request uses “here,” use an explicitly shared location as a candidate and record its provenance. Coarse IP location can help formulate a confirmation question when available and authorized. It cannot establish residence, legal jurisdiction, or either end of a shipment. Keep shipment origin and destination in distinct fields.
3. **Vague words.** Run the local dictionary for synonyms, taxonomy groups, and multiword action masks. Use YAKE as a local candidate extractor when it improves clause retrieval within the budget. Search alternatives under the same authorized source scope and preserve the original candidate set and snapshot.
4. **Ambiguous phrases.** An optional model receives the phrase, minimal surrounding context, and candidate meanings. It returns candidate interpretations and any distinction to confirm. For example, “pass the responsibility” can suggest two actions, direct handover and appointment by a court.
5. **Remaining gaps.** An optional model receives the original request, the verified rule excerpts, and the unresolved checks. It returns proposed rule IDs, missing fact names, or scoped search hints. CPU-LLM validates each item and owns all applicability and decision checks. The current approved-policy assistant already supports suggestions for rule IDs and missing facts.

## Inputs and outputs

Keep the original request intact. Add browser context, clarified facts, alternate search terms, and new passages as separate records. Each record carries a kind, value, provenance, and verification status. Unconfirmed model suggestions and device hints can steer retrieval or clarification. Only established case facts and verified, applicable evidence enter the rule decision.

Each round records its targeted gap, accepted inputs, new chunk IDs, engine result, and stop reason. At the end, return the supported parts of the answer and ask the smallest question that can change the unresolved part. If a rule is missing, identify the missing rule or source. Avoid presenting an evidence gap as a fact the user can confirm.

## First replay

Use the six frozen policy mismatches and retain the 18 previously matched cases as a regression control. Compare CPU-only recovery with model assistance under the same budgets. Score correct partial answers and clarifications separately from changes to the benchmark's yes/no labels.

- Capital gains tax should ask for the missing sale and residence facts even when the rule is already ranked first.
- Deputyship should distinguish direct handover from formal appointment and the subsequent account application.
- Mobility-vehicle VAT should seek a refund rule for an already completed purchase and preserve who is claiming.
- Farm registration should distinguish the update procedure from any duty to update.
- Customs should reject an inbound UK rule for a UK-to-South-Africa gift even if browser location is in the UK.
- Employment should address the email as evidence separately from compensation for pay, leave, and termination.

Track supported resolutions, unnecessary questions, unsupported claims, added search and model calls, and stop reasons. Verify that repeated hints, conflicting location hints, unavailable models, and missing sources do not alter a verified decision.

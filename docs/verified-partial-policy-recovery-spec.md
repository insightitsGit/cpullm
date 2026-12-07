# Verified partial policy recovery

Policy recovery appends one focused follow-up after a partial or insufficient
answer when a reviewed rule shows that changing an unknown case fact changes
the decision or determines whether the rule can settle the case. A reviewed
claim plan can provide the question wording. Recovery preserves verified content
and citations. A missing approved rule remains a policy evidence gap.

Status — Implemented for caller-supplied reviewed claim plans. Automatic claim-plan coverage and source expansion remain open.

## Request lifecycle

The normal CPU-LLM answer runs first. An insufficient result can enter the staged
ChorusGraph recovery path. Strict lookups, blocked requests, unavailable sources,
and pending request clarifications retain their existing handling.

1. Local recovery checks available date and location context, dictionary action
   masks, and optional YAKE keyphrases. These inputs guide search.
2. The first recursive pass searches keyphrases independently, keeps scoped
   passages, and reruns the original request. Grammar Logic extracts subject,
   action, and object. An optional coreference backend adds candidate bindings
   with original-text offsets. A candidate binding does not establish a case fact.
3. Prompt expansion packages the original request, grammar, bounded evidence,
   reviewed claims, and open conditions as both text and structured data.
4. The reviewed logic stage checks a caller-supplied claim plan against the
   grammar, applicable scope, polarity, and quantifier. PrismThinker evaluates
   approved rules. PrismShine checks cited excerpts, and the staged path requires
   the governing quotation to appear in the expanded evidence.
5. The gap resolver identifies case facts and evidence gaps. Boolean witnesses
   show branches that hold other facts constant and reach opposite decisions.
   Approved typed rule links can expose related requirements and exceptions.
   Optional measured action statistics order retries within their category.
6. When the reviewed evaluation yields a partial, a second expansion carries the
   verified statement, assumptions, citations, and open claims into the next
   CPU-LLM pass. The pass searches for the open rule rather than replacing the
   original question. It stops on a verified answer, exhausted search options,
   a required user fact, or its retry budget.
7. The optional fallback can send the final expanded prompt to a configured
   LLM. The proposal remains unverified. A dense-vector retry can run even
   when the LLM is disabled. It retrieves within the original source scope and
   passes any new evidence back to CPU-LLM for evaluation.

## Entry points and receipts

- `app.ask(question, recovery={"staged": True, "reviewed_plans": plans})`
  runs the staged CPU pipeline and returns its stage trace.
- `app.prepare_expanded_policy_prompt(question, plans=plans)` returns the
  structured policy payload and rendered prompt.
- `await app.suggest_policy_fallback(question, complete=None, plans=plans)`
  runs the fallback path with the LLM disabled. Supply a callback to enable
  LLM proposals, and `cognition=True` to include optional planning notes.
- `app.resume_policy_gap(question, plans, answers)` reevaluates only explicitly
  confirmed requested facts under the reviewed plan. Answers are keyed by claim
  ID and fact name. Each answer is Boolean.

Trace entries record retrieval prompts, returned and new chunk IDs, approved
claim decisions, missing facts, whether each stage ran, and the stop reason.
The expanded prompt and traces can contain scoped source excerpts. Keep
distribution within the same authorization boundary.

## Verified result and remaining gaps

The frozen 24-case replay returned **18/24 full-label matches**, zero regressions,
and three verified partial answers. Qwen was disabled in the final comparison.
The replay uses a frozen reviewed-case evaluator for the original decisions and
manually approved plans for the partial-answer checks.

- **Deputyship:** The source prohibits direct handover and permits a
  court-appointed replacement to apply to manage the account. The benchmark
  gives a single yes/no label to a question with two readings.
- **Mobility-vehicle VAT:** The staged path proves conditional own-use relief
  for an eligible good. The source does not establish vehicle eligibility or an
  applicable post-purchase refund rule. The targeted and vector searches did
  not find additional evidence within the frozen scope.
- **Employment:** The source supports using the offer email as evidence of
  terms. It does not settle compensation for early termination, pay, or leave.
- **Other benchmark misses:** The home-sale tax decision depends on case facts.
  The farm-registration question needs a rule that establishes a duty in the
  stated situation. The export scenario needs a source applicable to goods
  sent from the UK to South Africa.

Typed-rule lookup reported no applicable publication for the open VAT and
compensation claims. The benchmark has yet to show a successful typed traversal
that resolves a real open claim. Automatic discovery and review of claim plans
and additional policy sources remain open. Any expanded-source experiment
should have its own snapshot and scoreboard.

See the [recovery design](evidence-recovery-spec.md), [model comparison](policy-model-comparison.md),
and [final 24-case stage trace](../output/ai-discovery/policy-revisions/policy-24-expanded-partial-rerun.json).

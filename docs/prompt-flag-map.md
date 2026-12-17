# Prompt flags → agentic consumers

`invent` selects the taxonomy-driven invention node. The natural-language triggers,
API option and disclosure are defined in [taxonomy-driven invention](taxonomy-invention-spec.md).

`nammade` selects the equilibrium scan. `Nammade: light speed.` or
`ask(..., nammade=True)` compares that query with authorized spans. Ordinary
paragraphs are admitted by the trained dense core at cosine 0.62. Explicit
`Nammade span:` records still use the residual cap. Word pairs in a span
take their relation from that span's Nammade polarity, structure, scale, and
density. Standalone research and investigation commands can also select the scan.
Explicit invention and hypothesis routes can attach diagnostics to their own
response. Strict evidence disables the scan. See [the Nammade node](nammade-channel-equilibrium-node.md).
`Research`, `Investigate`, and invention or hypothesis commands then run
[the abductive bridge](abductive-bridge-node.md) on those comparisons. The
bridge is a post-stage. It is not a prompt flag and it has no OpenAPI field.

Generated from `cpu_llm.flag_contract.FLAG_BINDINGS`. The JSON companion is tested for exact registry agreement.

The `graph.core` record lists the nodes reached through ordinary graph entry.
The six channel records cover the retrieval channels. The optional `state.*`
records describe explicit flags and recognized prompt forms. Graph compilation
checks that every registered node has a map entry and every mapped graph
consumer is registered.

- `CrossDomain: Casas-Ibarra.` or `Research Casas-Ibarra using KBs: physics, math.` selects CrossDomain. A join over structured numeric claims can invoke Constraint Check. [CrossDomain spec](cross-domain-research-spec.md)
- `Constraint Check: Leptogenesis using KBs: physics, math, experiment.` requests the numeric comparison directly. Strict evidence mode disables both cross-domain invention routes. [CrossDomain spec](cross-domain-research-spec.md)
- `List chunks for notes.pdf.` selects scoped inventory. `Delete chunk notes-p0001.` previews an exact chunk deletion. The confirmation API and team role checks control the mutation. [Chunk management spec](chunk-management-spec.md)
- `What did John eat?` selects the event-frame node for a supported actor and action question. A verified object answer retains the source citation. [Benchmark follow-up spec](node-benchmark-followup-spec.md)

`request.document` activates the bounded quotation-document workflow for explicit
genres and supported long topic overviews. It runs `document_plan`,
`document_snapshot`, `document_coverage` and `document_render`, independently of
the ordinary graph. Caller/guard/time constraints apply before quotation
selection. See [the document contract](document-workflow-spec.md).

`request.style` is an explicit Python API or prompt-directive control consumed by the separate
`stylistic -> style_verify` output subgraph after canonical judgment/repair and
before layout rendering. It publishes a companion only for supported accepted
facts or document claims. Strict evidence bypasses it. Prompt tone controls work
through Python and HTTP text; API tone overrides prompt tone. No HTTP style field
is added, and response length alone does not activate tone. See [tone triggers](stylistic-generation-spec.md#trigger-checklist).

`request.small_talk` is a pre-graph default consumed by `conversation.reply`.
It produces guarded, complete-turn built-in social responses and preserves
substantive content after greeting prefixes. Operator disable wins; it never
licenses factual evidence or learned generation. See [the contract](conversation-spec.md).

`request.strict_evidence` is a pre-graph policy consumed by
`strict_evidence.answer`: API/header/prompt activation or an operator floor
bypasses ordinary agent nodes and learned generation. Version 2 selects bounded
evidence quotations, exact arithmetic, or abstention. Enable wins; see the
[strict policy specification](strict-evidence-spec.md) for limits and refusals.

| Flag | Origin / example | Consumer | Stage | Enforcement / behavior |
|---|---|---|---|---|
| `state.deep` | prompt or explicit API override; Deep search | `deep` | graph | Wider authorized search; not enabled by response length. |
| `state.creative` | prompt or explicit API override; Imagine a story | `gather`, `imagine` | graph | Gather before imagination; no factual proof exemption. |
| `state.compare` | recognized prompt / internal interpretation; Compare X and Y | `compare` | graph | Compare explicitly named sides. |
| `state.summarize` | recognized prompt / internal interpretation; Summarize X | `brief` | graph | Produce source-backed summary units. |
| `state.explain` | recognized prompt / internal interpretation; Why did X stop? | `brief` | graph | Prioritize supported causal explanation. |
| `state.list` | recognized prompt / internal interpretation; List X facts | `brief` | graph | Produce verified list units. |
| `state.sources` | recognized prompt / internal interpretation; Cite the sources | `brief`, `reply` | graph | Select and display source references. |
| `state.math` | prompt or explicit API override; Calculate 2 + 3 | `math` | graph | Independent arithmetic from prompt fields. |
| `state.finance` | prompt or explicit API override; Check this refund | `finance` | graph | Check supplied finance fields. |
| `state.frame` | recognized prompt / internal interpretation; What did John eat? | `frame` | graph | Resolve a source-backed event frame. |
| `state.draft` | recognized prompt / internal interpretation; Draft a letter about X | `reply` | graph | Document catalog is rendered inside reply; no separate draft node. |
| `state.discover` | API-only; API discover=True | `discover` | graph | API-only follow-up suggestions after reply; never inferred from layout. |
| `response_plan.flags.long_response` | explicit prompt presentation or derived default; Long response about X | `retrieve`, `brief` | budget | Derived depth/size indicator; consumers use validated numeric budgets. |
| `response_plan.flags.expand_retrieval` | explicit prompt presentation or derived default; Explain X in 20 sentences | `retrieve` | budget | Must agree with long_response; use retrieval_budget, not the deep-search agent. |
| `response_plan.flags.extended_overview` | explicit prompt presentation or derived default; Elaborate on X | `brief` | budget | Long response plus overview mode; direct factual slots are unchanged. |
| `response_plan.flags.table` | explicit prompt presentation or derived default; as a table | `render_response` | post_graph | Tabulate plus built-in Jinja layout after judgment. |
| `response_plan.flags.bullets` | explicit prompt presentation or derived default; as bullet points | `brief`, `render_response` | presentation | Overview uses list producer; a direct fact remains a fact. |
| `response_plan.flags.numbered` | explicit prompt presentation or derived default; as a numbered list | `brief`, `render_response` | presentation | Use verified item boundaries and numbered layout. |
| `response_plan.flags.report` | explicit prompt presentation or derived default; as a report | `render_response` | post_graph | Built-in task-response report; distinct from legacy draft report. |
| `response_plan.flags.html` | explicit prompt presentation or derived default; as an HTML report | `render_response` | post_graph | Escaped HTML output; does not choose a factual agent. |
| `response_plan.flags.markdown` | explicit prompt presentation or derived default; as a Markdown table | `render_response` | post_graph | Markdown representation; default does not force a template. |
| `response_plan.flags.template_requested` | explicit prompt presentation or derived default; Please use a table | `render_response` | post_graph | Explicit layout indicator; validated against format/media. |
| `prompt_intent.channels.dense.active` | recognized request form / channel evidence; Any content query | `retrieve`, `dense` | channel | All six channel nodes evaluate; active is a signal, not a graph skip or proof. |
| `prompt_intent.channels.relational.active` | recognized request form / channel evidence; What does X have? | `retrieve`, `relational` | channel | All six channel nodes evaluate; active is a signal, not a graph skip or proof. |
| `prompt_intent.channels.disentangled.active` | recognized request form / channel evidence; How do X and Y differ? | `retrieve`, `disentangled` | channel | All six channel nodes evaluate; active is a signal, not a graph skip or proof. |
| `prompt_intent.channels.hyperbolic.active` | recognized request form / channel evidence; What type is X? | `retrieve`, `hyperbolic` | channel | All six channel nodes evaluate; active is a signal, not a graph skip or proof. |
| `prompt_intent.channels.identity.active` | recognized request form / channel evidence; Who is X? | `retrieve`, `identity` | channel | All six channel nodes evaluate; active is a signal, not a graph skip or proof. |
| `prompt_intent.channels.causal.active` | recognized request form / channel evidence; Why did X stop? | `retrieve`, `causal` | channel | All six channel nodes evaluate; active is a signal, not a graph skip or proof. |

## Research planning and explicit cycle exploration (unreleased)

Ordinary document requests additionally activate `document_compose` and
`document_inverse_verify` for neutral, source-bound predicate composition.
This does not infer a tone request. Explicit `request.style` remains separate;
strict documents bypass both construction paths. Document ceilings are 500
atomic records and 20,000 effective body words; normal short-answer ceilings
remain unchanged. See [the composition contract](long-document-composition-spec.md).

`request.document.research_plan` activates curated research questions for ordinary
document requests and recalls one explicit relation layer from the same bounded
authorized snapshot. It never infers class inheritance or causal conclusions.
Strict documents preserve their existing selection path.

`request.cycle_search` is an explicit loop prompt or Python/HTTP object with a
seed and optional limits. It runs cycle_snapshot -> cycle_explore -> cycle_compose
-> cycle_verify outside the ordinary graph. It composes source clauses in path
order and preserves all six channel receipts; document requests share the same
authorized snapshot. It is disabled by a strict request/operator floor. See
[usage and limits](research-cycle-user-guide.md). New flags do not change the
number of ordinary graph nodes.

## Math node (1.17.0)

`request.compute` is selected by `Math: <problem>`, `Compute: <problem>`, a recognized natural form (solve,
differentiate, integrate, limit, factor, k-th root, primality, gcd, factorial, modular inverse, matrix, sum,
simplify) whose expression parses, or `ask(..., compute=True | {"problem", "max_seconds"})` and `"compute"` on
`/v1/ask`. Stages: `math_parse` (AST allow-list, no eval), `math_solve` (budgeted worker process) and `math_verify`
(an independent check). Statuses: `computed`, `computed_approximate`, `unverified`, `partial`, `needs_clarification`,
`unsupported`. Plain square roots and arithmetic stay with the `math` graph node. Strict publishes only `computed`.

## Derive node (1.17.0)

`request.derive` is selected by `Derive: <problem>`, a recognized natural proof form (`Show`/`Prove`/`Verify
<A> = <B>`, `Show <E> is even`/`odd`/`divisible by <m>`, `Show sum of <E> for <k> from <a> to <b> = <R>`,
`Show <r> is a quadratic residue mod <m>`), or `ask(..., derive=True | {"problem", "max_seconds", "reframe"})`
and `"derive"` on `/v1/ask`. The `Derive:` prefix forces the route; the text after it must still match the
grammar. `Simplify <E>` stays with the Math node and `Explain <E>` is not claimed from a bare prompt. Derive is
its own pre-graph route and is pure (no database): `derive_unfold` finds the cited definitions and rules,
`derive_connect` runs bounded best-first rewriting and reframes into other representations, and `derive_check`
checks every step and the result. Statuses: `computed` (exact check), `computed_approximate` (numeric check),
`unsupported` (a false statement, with a counterexample, or a solver error), `partial` (budget stopped it),
`needs_clarification`. Strict publishes only `computed`. The response carries a `derive` receipt; nothing is
indexed.

## Frontier hypotheses (1.15.0)

`request.frontier` is selected by `Frontier: <topic>.`, `ask(..., frontier=True)`
or `"frontier": true` on `/v1/ask`. An object form, `{"topic": ..., "limits": {...}}`,
sets the topic and budgets. Frontier is its own pre-graph route; it does not run
inside `Research`. It reads one authorized snapshot (`frontier_snapshot`), streams
every relation combination around the topic in batches (`frontier_generate`), and
filters each candidate through `frontier_abductive`, `frontier_deductive` and
`frontier_pre_thinker` before `frontier_rank` returns 10 to 50 hypotheses (hard
cap 50). A shortage is reported, never padded. Every entry is an
`UNVERIFIED_HYPOTHESIS` with `promotion: blocked`, and the node never writes to the
index. Round, time, memory, edge and candidate budgets set `incomplete` when they
stop the run. Strict evidence disables the route. The response carries a
`frontier` receipt and the standard invention note. See
[the Frontier design](frontier-node-design.md).

## Deepen (1.15.0)

`request.deepen` is selected by `Deepen: <hypothesis>.`, `ask(..., deepen=<hypothesis>)` or `"deepen": ...` on
`/v1/ask`. The value is a hypothesis object from a Frontier receipt (preferred), its text, or `true`. Deepen is a
pre-graph route over one authorized snapshot. It runs `deepen_snapshot`, `deepen_links`, `deepen_evidence` and
`deepen_plan`, and returns evidence for and against each link, source predictions, existing setups, confounders
and a test plan. The hypothesis stays unverified and is never written to the index; strict evidence disables the
route. See [the Deepen node](deepen-node.md).

### Natural-language routes to Frontier and Deepen

`classifier.specialist_plan` reports `frontier` and `deepen` alongside the other specialists, with precedence
`deepen`, `frontier`, `nammade`, `crossdomin`, `invention`, `research`. The routing rules are in
`cpu_llm.hypothesis_routes`:

- The **explicit forms** `Frontier: <topic>.` and `Deepen: <hypothesis>.` always route.
- The **natural forms** route only when no other specialist claims the prompt, so every existing trigger keeps
  its route ("Generate new hypotheses about X" stays invention; "Investigate X" stays research).
- A polite shell ("Could you please …") and the prompt-ingestion inquiry shell ("I'd like to know …",
  "I was wondering …") are removed before matching.

Frontier, natural forms:
- "Explore the open questions (frontier, unknowns, hypothesis space) of X"
- "What unexplored (untested, hidden, overlooked) connections (mechanisms, hypotheses …) exist around X?"
- "Find (list, suggest, surface) untested (non-obvious, novel) hypotheses (ideas, links …) about X"
- "What don't we know about X?" / "What does the literature not know about X?"
- "What might be true about X that no paper states?"
- "Frontier hypotheses about X"

Deepen, natural forms. The rest of the prompt must parse as a hypothesis in a Frontier form:
- "Check (test, examine, evaluate, probe, vet) this hypothesis: …"
- "Is it plausible (true, likely) that …?"
- "How well supported is the hypothesis that …?"

Session follow-up: after a Frontier answer in the same `session_id`, "Deepen idea 3", "Check hypothesis #2" or
"Examine number 5" deepens that entry. Without a session, or with a number outside the list, the reply asks for
clarification. Ordinary questions such as "What is the frontier of AI?" or "What do we know about X?" keep the
normal answer path.

Unreleased Deepen research options: a `deepen` object with `hypothesis` accepts
`definitions`, `protocol`, `novelty`, and `external_review`. It keeps the same
Deepen route and guard/strict policy. Definitions refine the review plan, not
the KB. `novelty=true` searches the authorized snapshot for potential overlap;
`external_review=true` additionally requires an operator-registered literature
adapter and never enables an LLM fallback. After Deepen in the same scoped
session, `Go deeper`, `Explain more`, and `Deepen further` select the next
unresolved research requirement. Without remembered Deepen context they keep
the existing conversation path. See [the research assessment contract](deepen-node.md#research-assessments-1160).

## Explicit rule inference

**Policy:** followed by **Source:** and **Scenario:** on separate lines evaluates
an authored Boolean policy section. **Approved policy:** adds an **Effective on:**
line and selects a reviewed publication with verified original evidence.
[Policy execution](policy-rule-node-spec.md) · [Approved ingestion](approved-policy-ingestion-spec.md)

The repository source includes an experimental InferenceNode for registered
rule forms. For example, ingest “The elephant is bigger than the donkey” and
“The donkey is bigger than the cat,” then ask “Infer whether the elephant is
bigger than the cat.” A successful result uses `derived_inference` and includes
an independently replayed proof with both source spans and the versioned rule.
A contradictory premise produces a conflict. Missing support produces a
nonanswer, and exhausting a resource limit produces a partial result.

Python and HTTP clients can pass an `inference` object with `subject`,
`relation` (`bigger_than`, `has`, `member_of`, `subclass_of`, `physical_part_of`,
`physically_contains`, `located_in`, or `requires`), and `object`. Direct supported
questions also trigger the service. Research/Innovation/Nammade/CrossDomain share
bounded deduction; combined research defers Nammade's check to its coordinator.
CrossDomain uses only selected prefixes.

Explicit `Temporal: sources: ...`, `Induction: sources: ...`, and
`Abduction: sources: ...` commands (or `inference={mode, source_ids}`) select
structured evidence analysis. They return calculations, estimates or unverified
hypotheses, not rule proofs. Strict Evidence Mode refuses all these derived-answer
routes. Inference is an external service, not a registered graph stage. Public
standalone inference is owned by `execute_inference`. Ordinary questions retain
their answer and can attach receipts over retrieved rows only, without a snapshot
fetch; in strict mode they retain quotation answering. Unsupported explicit commands ask
for clarification. `classifier.specialist_plan` provides one record of specialist
seeds and precedence; execution still applies authorization and session controls.
[Formats and examples](../inference-guide.md).

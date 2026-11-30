# CPU-LLM node graph and research playbook

Use ordinary answers to establish facts, Frontier to propose mechanisms, and Deepen to assess a selected claim. Treat novelty and experimental validation as separate decisions. This guide covers the ordinary graph and the specialist routes an agent can call. [Prompt and flag contract](prompt-flag-map.md)

## Ordinary answer graph

A normal answer starts with the ordered stages below. The graph chooses optional specialists from the prompt and API flags. Internal stages have no separate public call. Read routing receipts for the nodes that actually ran.

1. **guard** applies request policy before retrieval.
2. **retrieve** fetches the authorized candidate passages.
3. **resonate** evaluates how the query relates to the retrieved material.
4. **dense** contributes embedding-based similarity.
5. **relational** contributes relation evidence.
6. **disentangled** contributes evidence for distinctions.
7. **hyperbolic** contributes hierarchy and type signals.
8. **identity** contributes identity and entity signals.
9. **causal** contributes causal signals.
10. **catalog** gathers matching article context.
11. **detail** extracts additional matched details.
12. **spans** builds the passage-bound span inventory.
13. **think** builds the evidence reasoning context.
14. **cognize** ranks or organizes evidence for the requested answer.
15. **grammar** checks construction against the available evidence and span constraints.
16. **shine** applies an answer check before delivery.
17. **model01** attempts sentence generation when the graph takes that branch.
18. **reply** composes the public answer, quotations, or abstention.

The remaining nine registered nodes are conditional:

- **deep** expands candidate retrieval. Call an ordinary evidence question with `deep=True` after a focused first pass misses useful source material.
- **compare** separates named sides and searches them individually. Give it explicit sides and ask one comparison at a time.
- **brief** selects evidence for summaries, explanations, and lists. Specify the topic and desired depth.
- **math** checks supplied arithmetic. Keep inputs and units explicit.
- **finance** checks supported finance fields. Supply the actual values and rules.
- **frame** resolves supported event roles, such as what an actor ate. Name the actor and action.
- **gather** collects material for the creative branch.
- **imagine** uses that material for a creative response.
- **discover** offers API-only follow-up suggestions via `discover=True`.

Use `routing.executed_nodes` when present. Compound answers may report their outcomes per task. An activated retrieval channel contributes a signal, and publication still depends on the evidence checks. [Graph implementation](../src/cpu_llm/pipeline.py)

## Specialist routes

- **Frontier** proposes cited, unverified hypotheses. Use one broad topic and one focused topic with an explicit mechanism and outcome. Save both receipts and retain alternative candidates.
- **Deepen** checks individual links and their composition. Pass the full Frontier object to retain its evidence or use a numbered follow-up in the same session. Inspect verdicts, supporting and contrary evidence, and any test-readiness status your version returns.
- **Research / Investigate** maps established findings and gaps. Call it when you need a review of the evidence landscape.
- **Invention / Innovation** looks for interventions or designs. Give it a failure mode, mechanism, and constraints. Ask for a measurable difference from the existing method.
- **Nammade** compares authorized passages through its own channels. Treat promising connections as leads and specify a measurable claim before testing.
- **CrossDomain** joins named knowledge bases. Use it when different literatures cover the mechanism and outcome.
- **Constraint Check** compares structured bounds or quantities. Check that units, populations, and conditions align before interpreting the comparison.
- **Cycle Search** searches explicit relation paths from a seed. Use it to inspect a proposed feedback loop and replay each edge.
- **Rule Inference** handles a supported rule and explicit premises. Keep and replay the proof receipt.
- **Strict Evidence** returns bounded literal evidence, exact arithmetic, or abstention. Use it for a specific verification question in a separate call from hypothesis generation.
- **Document** assembles source-backed material into a report or other supported format.
- **Style** creates an optional verified companion rendering. Apply it after reviewing the factual result.
- **Conversation** handles greetings and other supported social turns. Source-backed requests still need the evidence workflow.

The abductive bridge is an internal follow-on stage rather than a public prompt flag. Run one explicit specialist per request. Keep the caller limits and snapshot fixed across comparisons. [Routing and policy details](prompt-flag-map.md)

## Recommended agent workflow

1. **Define the question.** Record the intervention, baseline, metric, and conditions. Start with primary sources and preserve previously useful sources when testing corpus additions.
2. **Establish what is known.** Ask one ordinary evidence question per key premise. Use Deep Search for a specific retrieval gap. Compare passages found and evidence accepted independently.
3. **Generate candidates.** Run Frontier on broad and focused prompts with the same source scope. Use separate session IDs for independent runs. Request `deepen_top: 0` explicitly when you want to choose which hypotheses receive further checks.
4. **Group by mechanism.** Use `mechanism_shortlist` if your checkout returns it. Otherwise group by the proposed cause or intervention and retain the candidate IDs, citations, and alternatives. Compare whether each idea is specific, distinguishable from prior work, and falsifiable. Keep the decision to pursue a candidate optional.
5. **Review selected leads.** Pass the original candidate to Deepen. Resolve terminology or conflicting evidence before treating a plan as ready. For a coverage gap, add sources that address the missing link. For a budget stop, record which stage was incomplete before changing limits.
6. **Check novelty independently.** On builds that support it, use Deepen's local overlap review and an approved literature adapter when available. Read the closest papers and compare the exact mechanism, experimental conditions, and claimed contribution. A novelty score or an empty search alone cannot establish novelty.
7. **Test and report.** Freeze the baseline, prediction, and failure criterion. Run a reproducible test with positive and negative controls. Keep the source claim, engine hypothesis, and measured result attributable to their respective evidence.

### Portable Python sequence

Assume the caller already opened an Appliance for the intended knowledge base. The calls below work without the newer Frontier screening and Deepen review options.

~~~python
question = "How much did vToken reduce retained KV blocks per request compared with Naive-Evict?"
evidence = app.ask(question, session_id="kv-evidence")

if evidence.get("answer_status") in {"unsupported", "insufficient_evidence"}:
    expanded = app.ask(question, deep=True, session_id="kv-evidence-deep")

exploration = app.ask(
    "Frontier: token-level KV eviction and whole-page reclamation.",
    frontier={"deepen_top": 0},
    session_id="kv-frontier",
)

# Inspect the returned hypotheses and choose a candidate by ID before reviewing.
# candidate is the full object from exploration["frontier"]["hypotheses"].
# review = app.ask("Check this hypothesis.", deepen=candidate, session_id="kv-frontier")
~~~

### Version differences and performance

Some builds default to checking the first five Frontier results. Newer builds make leading checks opt-in and support `frontier={"screen": True, "deepen_top": 0}`. Set the shared `deepen_top` field explicitly and consult the installed contract before passing newer options. When a few leading checks are enough, `deepen_top` can reuse Frontier's graph but spends part of the same request budget.

Measure elapsed time, execution status, candidate count, distinct mechanisms, accepted evidence, and findings with a usable next step. Keep a small frozen set of questions for prompt and corpus changes. A larger candidate count can hide loss of a useful lead, and repeating the same prompt on the same corpus can reproduce the same ordering.

In the vToken regression, the question originally returned no accepted answer evidence. The comparison fallback now uses a bounded authorized snapshot to quote the exact sentence when one sentence binds the named method, baseline, direction, metric, and percentage. Four live controls with a mismatched baseline, metric, direction, or source scope still withheld an answer. [Comparison implementation](../src/cpu_llm/source_comparison.py) · [Regression tests](../tests/test_source_comparison.py)

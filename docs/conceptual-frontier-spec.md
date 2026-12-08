# Conceptual Frontier pilot

The opt-in Python entry point is `app.conceptual_frontier(topic, caller=caller,
as_of=timestamp)`. It retrieves up to 24 authorized chunks, uses Frontier's
source-bound relation extraction, and runs a fixed three-node chain. Existing
Frontier and Discovery Synthesis also expose the result as an advisory receipt.
The ordinary policy-answer path remains governed by approved policy rules.
For a question, the pilot extracts a target concept using Grammar Logic before
attempting a mapping. Questions without a supported concept return
`no_target_concept`.

1. Analogical reasoning finds parallel relations and emits a structural
   mapping containing endpoints, relation type, and two premise IDs.
2. Abductive reasoning ranks candidate endpoints using relative support from
   those mappings. That score is uncalibrated search priority.
3. Argumentation checks explicit counterevidence in the retrieved graph and
   records disputed candidates. The result carries exact cited premises and
   remains `UNVERIFIED_HYPOTHESIS`. No corpus writes or automatic promotion.

The pilot uses operation, edge, output, memory, and time limits. Strict evidence
mode disables it. The fixed chain exercises a typed handoff. Dynamic scheduling,
more adapter chains, and Derive and Math validation are outside the pilot.

## Frozen 24-case policy check

The reference is the existing ConditionalQA selection of 24 cases and 17 sources.
It scored **18/24 full-label matches**, with three recorded partial replies and no
regressions. Later evidence review distinguished a conditional deputyship answer,
a VAT refusal with supporting context, and an employment partial. Keep those
claim-level outcomes separate from exact-label matching.

Frozen case order:
`dev-70`, `dev-132`, `dev-224`, `dev-118`, `dev-136`, `dev-78`,
`dev-50`, `dev-163`, `dev-4`, `dev-95`, `dev-28`, `dev-119`,
`dev-162`, `dev-33`, `dev-104`, `dev-113`, `dev-204`, `dev-17`,
`dev-205`, `dev-71`, `dev-216`, `dev-168`, `dev-131`, `dev-86`.

[Frozen questions and recorded outputs](articles/how-can-ai-apply-policy-without-guessing.md#appendix-a-all-24-frozen-questions-and-recorded-replies)
· [Policy recovery spec](verified-partial-policy-recovery-spec.md)

For a local replay, use the original ConditionalQA JSON files, source snapshots
and reviewed fixtures under `output/ai-discovery/policy-revisions`, the saved
VectorPrism benchmark index, and the same authorized single-document scope for
each question. Run `replay-policy-expanded-partial.py` from that local
experiment directory with the benchmark PostgreSQL DSN configured. This runner
is retained with the local reproducibility artifacts. Its output is
`policy-24-expanded-partial-rerun.json`.

To exercise Conceptual Frontier against the same cases, make a separate advisory
call for each frozen question using its original caller scope and snapshot. Log
the stop reason, exact premise references, candidate count and disputed status.
Preserve the original verified label. Compare against the independent reasoning
panel or direct Frontier using the same source budget before claiming a discovery
gain. A generated candidate never earns policy-answer credit by itself.
The combined local runner is `replay-policy-conceptual-frontier.py` and its
receipt is `policy-24-reasoning-panel.json` in the same experiment directory.
It records the original questions, exact replies, each staged recovery step,
and the full 18-node panel for the six baseline misses. The panel runs on
question frames derived from Grammar Logic and sees only returned policy
passages. Question frames have no verified premises and cannot change the
policy decision. In this replay 14 nodes applied to each frame. Analogy,
case-based, spatial and temporal reasoning had no valid inputs.

Standard Frontier and Discovery Synthesis expose a bounded Conceptual Frontier
receipt over the first 24 rows of their authorized snapshots. Frontier also
attaches the 18-node panel to its top ranked hypothesis. Discovery Synthesis
uses its existing configurable panel on ranked survivors, five by default.
The advisory receipts leave the verified answer and discovery ranking intact.

The first corrected replay preserved **18/24** full matches, with zero
regressions and three recorded partials. Conceptual Frontier emitted one
unverified candidate on `dev-78` and none on the six benchmark misses.
Three cases had no supported target concept and twenty had no structural
mapping. This establishes no improvement on the policy benchmark.

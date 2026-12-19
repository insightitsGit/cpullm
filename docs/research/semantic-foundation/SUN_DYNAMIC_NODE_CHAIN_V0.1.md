# SUN dynamic node chain (experimental, shadow only)

## Existing engine reuse

`compound/executor.py::execute` already supports bounded DAG execution, stable receipts,
follow-up generation and fingerprint deduplication. Use it with a private registry
of two lightweight adapters; do not recursively call the public compound orchestrator,
reload a corpus snapshot, register new global capabilities, or create a scheduler.
`compound/discovery/synthesis.py` already provides `RelationIndex`, `recombine`,
`extend`, `alternatives`, and `competing`. Feed these from existing explicit source
relations, not from foundation draft rules or dense similarity. `ReasoningContext.advise`
uses the existing foundation reasoning panel and 18-node registry; only nodes with
valid inputs are applied. The existing logical compiler/binding/verifier is the only
proof path; a hypothesis cannot become its premise.

## Execution

After each unresolved retrieval round (including a round with no new rows), construct
an authorized relation packet from the currently retrieved chunks. Record exact span,
source digest, original predicate, and direction. Qualified/negated/modal candidates
remain separate and are not flattened into unconditional edges. Use exact endpoint
joins (not head-noun/stem equivalence) for chain proposals. Goal focus may normalize a
leading determiner only; this is not entity resolution. Discovery's sign algebra is
not a physical law: retain `causes` on all-causal paths, `affects` on mixed paths,
and preserve each original relation and its evidence. All compositions are hypotheses.

The executor runs `sun.compose`, then schedules `sun.review` for the goal and up to
three selected relation candidates **from the actual composition receipt**. The
existing panel can apply fuzzy coverage and causal connectivity when valid; other
nodes report missing input. If an observed causal path reaches a mediator but not
the target, the review may nominate a missing-link query. That target joins existing
proof obligations and foundation searches; verified proof obligations retain priority.
If the goal is already connected, no missing causal link is nominated (connectivity
is not proof). A second round reuses the expanded authorized union. Existing binding
and conflicting/verified answers stop before any new advisory inference.

Flags `CPU_LLM_SEMANTIC_NODE=1`, `CPU_LLM_SEMANTIC_HOPS=1`,
`CPU_LLM_SEMANTIC_CHAIN=1` all default off. On the ordinary API only the previously
approved eligible shadow route executes. Independent replay can exercise the provider.
No external providers, writes, shared cache, answer promotion or changes to original
engine. Two existing hop rounds, four retrievals, 12 extra/40 total chunks and shared
cooperative 10-second deadline. Per round: at most 2 DAG rounds, 5 adapter calls, serial
execution, 3 candidate reviews plus goal. Deadline is cooperative, not a hard timeout.

## Validation and limitations

Tests: exact cross-chunk recombination with real causal node, dynamic next search
from a node receipt, deterministic repetition, reverse/qualified edge rejection and
scope isolation. Native CI must retain 24/24 original response contracts and replay
existing proof controls, plus two-source causal DAG control. Local results are not
native performance or accuracy claims. Current implementation covers unambiguous
single root binary goals and bounded paths, not arbitrary 18-node chaining, multiple
simultaneous goals, calibrated causality, executable physics rules or cross-domain
identity mapping. Extend method-specific inputs and independent review before wider
admission. The earlier 24-case independent automatic goal admission gap persists
until measured otherwise.

## Successor

The expanded vertical, horizontal and cross-domain implementation and revised
shadow limits are specified in [RCE v0.2](SUN_DYNAMIC_NODE_CHAIN_V0.2.md).

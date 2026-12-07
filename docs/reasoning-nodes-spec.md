# Conceptual-reasoning nodes

Status — Implemented. Branch `claude/cpullm-master-implementation-xlk0se`. Package `cpu_llm.reasoning`.

## Purpose

Eighteen modes of conceptual reasoning, each with a stable mathematical equivalent, exposed as uniform,
callable nodes. Fuzzy logic was the first (shipped as the generic-conceptual recovery pass); the rest follow the
same contract so the pipeline, the recovery passes and callers can invoke any of them on demand.

Each node is:

- **advisory** — it never changes a deterministic result, writes nothing to the index, and labels its output
  `UNVERIFIED_HYPOTHESIS` with `promotion="blocked"` and the provenance it used. This preserves strict-evidence
  mode, deny-by-default disclosure, and the rule that deterministic policy controls cannot be overridden and
  research hypotheses are never auto-promoted to fact.
- **two-way** — it offers `decide(...)` (take claims/evidence, return a graded verdict in `[0, 1]`) and
  `embed(...)` (produce the node's own representation first, to reason in that space). A node implements the
  modes it lists in `supports`.
- **stateless** — it holds no snapshot. The caller passes the authorized rows, the encoder and the payload, so
  tenant isolation and evidence provenance are the caller's existing guarantees, unchanged.

CPU-only operation is retained: `decide` modes need no model, and `embed` modes that need vectors degrade to a
documented skip when no encoder is supplied. No external LLM is introduced.

## Architecture

```
cpu_llm/reasoning/
  base.py        ReasoningNode (decide/embed), ReasoningResult (the advisory envelope)
  registry.py    name -> module:class; get(name), available(), describe()
  _vec.py        cosine, unit, softmax helpers for the embed modes
  <node>.py      one module per node, each a ReasoningNode subclass
```

`ReasoningResult.public()` is the common envelope:

```json
{"schema": "reasoning.<node>.v1", "node": "...", "mode": "decide|embed", "math": "...",
 "claim_status": "UNVERIFIED_HYPOTHESIS", "promotion": "blocked", "index_write": false,
 "value": 0.0, "label": "...", "detail": {}, "evidence": []}
```

`value` is the node's graded verdict in `[0, 1]`: a membership, probability, belief, posterior, acceptance
degree, necessity, and so on — comparable across nodes as "how strongly this node supports the claim", while
`label` and `detail` carry the node-specific reading.

### Calling a node

```python
from cpu_llm.reasoning import get, available, describe

get("causal").decide(edges=[("x", "m", 0.9), ("m", "y", 0.8)], cause="x", effect="y")   # -> ReasoningResult
get("analogical").embed(a=va, b=vb, c=vc)                                                 # -> representation
describe()                                                                                # roster + status
```

Through the appliance (callable anytime, advisory):

```python
app.reasoning_nodes()                                        # the roster
app.reason("probabilistic", prior=0.5, likelihood_if_true=0.9, likelihood_if_false=0.1)   # decide
app.reason("fuzzy", mode="embed", signals=[0.75, 0.45], theta=0.5)                        # embed
```

## The eighteen nodes

Each entry: the mathematical equivalent, the `decide` contract (inputs → graded verdict) and the `embed`
contract (inputs → representation).

### 1. Fuzzy — fuzzy set theory (membership functions, t-norms)
- **decide** `degrees, connective="and", tnorm="product"` → fuzzy-AND (t-norm) or fuzzy-OR (dual s-norm) of the
  membership degrees.
- **embed** `signals, theta` → each raw signal mapped to a membership degree by the linear ramp above `theta`.
- **recover** `topic, rows, encode, ...` → the applied generic-conceptual recovery pass
  (`cpu_llm.fuzzy_recovery`), kept as the source of truth; see `docs/research/open-problems-frontier/REPORT.md`.

### 2. Probabilistic — probability theory, Bayes' rule
- **decide** `prior, likelihood_if_true, likelihood_if_false` → posterior `P(H|E)` by Bayes.
- **embed** `scores | distances, temperature` → a probability distribution over candidates by softmax.

### 3. Analogical — structure mapping / vector arithmetic (a:b :: c:d)
- **decide** `a, b, c, d` → relation-parallelism `cos(b−a, d−c)`, mapped to `[0, 1]`.
- **embed** `a, b, c, candidates?` → the completion `c + (b − a)`; with candidates, they are ranked by cosine.

### 4. Causal — structural causal models, do-calculus (DAGs)
- **decide** `edges=[(src, dst, weight)], cause, effect` → strongest directed-path strength (product of edge
  weights, maximised over paths; cycles visited once).
- **embed** `variables, names?` → undirected association (cosine) matrix; direction is left to the SCM by design.

### 5. Counterfactual — potential outcomes / twin-network SCM
- **decide** `structural={node:[(parent,weight)]}, exogenous, intervention, outcome, factual?` → the linear SCM
  is solved on the factual exogenous values, then again with the intervention clamped while the same exogenous
  noise is kept (the twin network); the value is the normalised change in `outcome`.
- **embed** `factual_world, intervened_world` → `1 − cosine` between the two world embeddings.

### 6. Compositional — compositionality (function composition, vector binding)
- **decide** `parts, operator in {and, or, not, chain}` → the composite truth of the parts.
- **embed** `parts, binding in {sum, mean, convolution}` → one bound vector (`convolution` is HRR circular
  convolution).

### 7. Deductive — first-order logic, proof theory
- **decide** `facts, rules=[(premises, conclusion)], goal` → forward-chaining modus-ponens closure; `1.0` with a
  proof path if the goal is derivable, else `0.0`.
- **embed** `goal_vector, rule_head_vectors, top_k` → candidate next steps ranked by cosine to the goal.

### 8. Inductive — statistical inductive inference
- **decide** `supporting, total` → Laplace rule of succession `(k+1)/(n+2)` (a Beta(1,1) posterior mean).
- **embed** `instances` → the induced prototype (centroid) and its spread.

### 9. Abductive — inference to the best explanation
- **decide** `hypotheses=[{name, prior, coverage}]` → prior×coverage normalised to a posterior; the value is the
  best hypothesis's share, with the full ranking in `detail`. (Frontier's `abductive_check` is the applied,
  graph-level version.)
- **embed** `observation, hypotheses` → explanatory fit (cosine) of each hypothesis to the observation.

### 10. Rough-set — rough set theory (indiscernibility, lower/upper approximation)
- **decide** `granules, target` → approximation accuracy `|lower| / |upper|`, with the boundary region in
  `detail`.
- **embed** `items, threshold, ids?` → indiscernibility granules built by thresholded cosine (greedy).

### 11. Evidential — Dempster-Shafer belief functions
- **decide** `masses=[{frozenset: mass}], query` → Dempster's rule of combination (conflict-normalised), then
  belief and plausibility for the query; the value is the belief.
- **embed** `similarities, labels?` → a mass assignment over singletons with leftover mass on the whole frame
  (uncertainty), so weak evidence stays uncommitted.

### 12. Case-based — metric spaces, k-nearest-neighbours, prototypes
- **decide** `query, cases=[(vector, label)], k` → distance-weighted k-NN vote; the value is the winning label's
  share.
- **embed** `query, cases, k` → the k nearest cases as `(index, similarity)`.

### 13. Argumentation — Dung abstract argumentation frameworks
- **decide** `arguments, attacks=[(attacker, target)], query?` → the grounded extension (least fixed point of
  the characteristic function); the value is the accepted fraction.
- **embed** `arguments, vectors, oppose_below` → attack edges where two argument embeddings are opposed. Advisory.

### 14. Modal — modal logic, Kripke possible-worlds semantics
- **decide** `worlds_truth, accessible?` → necessity (true in all accessible worlds) and possibility (in some);
  the value is the necessity degree.
- **embed** `worlds, vectors, threshold` → an accessibility relation from similarity.

### 15. Temporal — Allen's interval algebra and linear temporal logic
- **decide** either `interval_a, interval_b` → the Allen relation (before, meets, overlaps, during, …), or
  `trace, operator in {always, eventually, never}` → the LTL check over a boolean trace.
- **embed** `events, times` → the events ordered by their time coordinate.

### 16. Spatial — mereotopology, the RCC-8 region connection calculus
- **decide** `region_a, region_b` (as element sets) → the relation: DC (disconnected), EQ (equal), PP/PPi
  (proper part / inverse), PO (partial overlap).
- **embed** `region_a, region_b, contain_above` → a relation hint from cosine overlap and the extent (norm).

### 17. Nonmonotonic — default logic (Reiter), circumscription
- **decide** `prerequisite, conclusion, facts, defeaters` → the default holds when the prerequisite is a known
  fact and no defeater is known; adding a defeater retracts it (nonmonotonic).
- **embed** `conclusion_vector, counterexamples, retract_above` → retract when a counterexample sits within the
  threshold of the conclusion.

### 18. Possibilistic — possibility theory (Dubois-Prade)
- **decide** `distribution, event` → possibility `Π(A)=max` over A and necessity `N(A)=1−Π(¬A)`; the value is
  the necessity (the cautious measure).
- **embed** `similarities, labels?` → a possibility distribution normalised so the most similar outcome has
  `π=1`.

## Applied recovery (`cpu_llm.reasoning_recovery`)

The nodes are used together where the deterministic engines find nothing on a topic. `reasoning_recovery(topic,
rows, encode)` — exposed as `app.reasoning_recovery(topic)` — takes the fuzzy conceptual reach and scores each
lead with an ensemble: **fuzzy** (membership), **inductive** (Laplace support from the number of distinct sources
carrying the relation), **evidential** (Dempster-Shafer combination into one belief), and **abductive**
(convergent endpoints ranked as competing explanations). It is advisory on the same terms as every node, and
skips with no encoder.

Two triggers, as requested:

- **Frontier found nothing on the topic** — the discovery **bridge** engine attaches it when its deterministic
  repair still ends `insufficient_evidence` (`discovery_bridge.reasoning_recovery`).
- **Invention** — the invention producer attaches it when the Invention core returns no proposal
  (`producers.invention.reasoning_recovery`).

Measured on the open-problems corpus it reproduces the fuzzy pass's reach (3/25) and adds calibrated,
source-weighted belief; see `docs/research/open-problems-frontier/REPORT.md`.

### Discovery Synthesis panel (`cpu_llm.compound.discovery.reasoning_panel`)

Discovery Synthesis evolves relation-chain hypotheses (`subjects -> via… -> object`, each link backed by a source
premise). `reasoning_panel(candidate, index, encode=…, peers=…)` runs the eighteen nodes against one such chain
and returns, per node, a graded reading or an honest `not_applicable` with the reason. A node runs only where a
*faithful* mapping exists — forcing a temporal or spatial node onto a chain with no such structure would
manufacture a meaningless number — so twelve logic/uncertainty modes always apply, three vector modes
(analogical, case-based, rough-set) apply with an encoder, and temporal/spatial report `not_applicable`.
`consensus` is the mean of the applied readings: a display aid, explicitly not a probability, and it never feeds
the synthesis score. `run_synthesis` attaches the panel to the top `reasoning_top` survivors (default 5, advisory
and post-scoring); it writes nothing and does not change the gate, novelty or score. A worked panel on a real
non-math lead is in `docs/reviews/2026-11-25-quantum-computing/reasoning-panel-note.md`.

### Consume in all directions: the unified router and shared aggregate

The nodes are reachable from every direction through one entry rather than per-surface wiring:

- **Direct claim** — `app.reason_about(subject, relation, object, via=…, premises=…, context=False)` (and the
  module function `cpu_llm.compound.discovery.reasoning_panel.reason_about`). The caller names a claim and nothing
  else: the router builds the candidate, selects the faithful modes, runs all eighteen, and returns the grouped
  summary. `context=True` pulls the authorized snapshot so competing/opposing evidence feeds the abductive,
  argumentation and non-monotonic modes; off by default so a direct call stays fast and needs no KB scan.
- **Synthesis** — `run_synthesis(..., reasoning_top=N)` attaches the same panel to the top survivors.
- **Recovery** — `app.reasoning_recovery(topic)` scores Frontier-insufficient / invention leads with the
  fuzzy→inductive→evidential→abductive ensemble (its own surface; leads are not relation chains, so it keeps its
  per-lead scoring rather than the 18-node panel).

Every panel surface reports the same way through `cpu_llm.reasoning.aggregate.aggregate(nodes)`, which groups the
readings by reasoning *family* (logic / uncertainty / structural / geometric), gives each family's mean, flags a
`conflict` when applied modes span more than `CONFLICT_SPREAD` with both strong support and strong doubt, and
writes one short `rationale`. It invents no reading and carries no verdict of truth: `consensus` stays a display
aid, every input is `UNVERIFIED_HYPOTHESIS`, and the output never feeds a score. So whichever direction a claim
arrives from, its node readings come back grouped and conflict-aware in one shape.

## Guarantees

- No node writes to the index, promotes a hypothesis, or alters a deterministic answer. Every output is
  `UNVERIFIED_HYPOTHESIS` with `promotion="blocked"` and `index_write=false`.
- `decide` modes are pure functions of their inputs and need no model (CPU-only safe).
- `embed` modes consume vectors the caller supplies; the caller is responsible for a working encoder. In this
  environment the pipeline tensor carries a 16-d non-semantic header, so similarity must use the dense core
  `PSMTensorContract.DENSE_CORE` `[16:384]` — see the fuzzy recovery harness and REPORT for the fix.
- Tenant isolation and evidence provenance are inherited from the caller's authorized snapshot; the nodes add no
  new data path.

## Tests

`tests/test_reasoning_nodes.py` — the registry (all 18 ready), the advisory envelope on every `decide`, each
node's exact maths, the `embed` representations, and the appliance dispatcher in both modes.
`tests/test_fuzzy_recovery.py` — the applied fuzzy recovery pass.

## Not in scope here (possible follow-ups)

- Registering the nodes as compound engines (capability ids, manifests, policy authorization, receipts) so the
  meta-orchestrator can schedule them like Frontier/Synthesis. Would reuse the existing registry, not replace it.
- An `ask(reasoning=[...])` option that attaches the panel to a finished answer in the legacy `ask` path. The
  direct `app.reason_about(...)` entry already covers calling the panel on any claim; this would additionally
  auto-extract the claim from a finished discovery answer's top hypothesis.
- Re-measuring the embed modes on the open-problems corpus after the dictionary/mask re-ingest, as done for
  fuzzy.

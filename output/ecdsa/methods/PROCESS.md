# How these ECDSA method proposals are produced

This document captures the end-to-end process the repository uses to turn a
curated knowledge base into **suggested, multi-step solution recipes** for a
family of goals. It is a methodology record, not a claim of novelty: every
recipe below is an assembly of *known* public facts. Nothing here is promoted
to verified knowledge.

## Standing guarantees

- All generated recipes carry `claim_status = UNVERIFIED_HYPOTHESIS`,
  `promotion = blocked`, `index_write = False`. The pipeline never writes
  proposals back into the factual index.
- The LLM / reasoning layer is advisory. The deterministic path search and the
  math node decide what is reported; the 18-node panel only annotates.
- Evidence provenance survives every stage: each step keeps the source
  document id and the exact quote it was extracted from.

## The lever: knowledge-base quality

The single biggest factor in output quality is **extraction cleanliness**.
Dense title+abstract prose yields fragment triples (e.g. a subject like
"difficulty in solving this problem"), which starve every downstream
generator. Clean, single-fact sentences yield clean concept edges.

We therefore curate `tools/research/ecdsa/facts.json`: 82 source-tagged,
single-fact sentences (`{"name": "ref:Source#NN", "paragraphs": ["<one clean
sentence>"]}`). Fact names must be unique — colliding names silently drop
documents on ingest. Each new run uses a **fresh namespace**, because
re-ingesting into an existing namespace *adds* duplicates rather than
replacing.

Controlled contrast that proves the lever: the same generators produce 8
grounded claims on the clean `ecdsafacts` KB and 0 on the dense `ecdlp` KB.

## Pipeline stages

1. **Ingest** the clean fact KB into an appliance namespace (`ecdsakb`, 82
   rows) at `output/ecdsakb/state`.
2. **Build a relation graph** (`cpu_llm.frontier.build_graph`). Verbs map to
   typed edges (causes, increases, decreases, constrains, supports, undermines,
   requires, is_a, has). Negation, hedges (may/might/could) and conditionals
   drop or soften edges, so defensive/uncertain statements do not masquerade as
   mechanisms.
3. **Polarity-aware path search** (`propose_methods.py`). Only non-hedged
   *forward* edges (`causes, increases, is_a, requires, supports, has`) are
   traversed; *preventive* edges (`undermines, decreases, constrains`) are
   excluded. This is what stops the spurious "deterministic nonces → key
   recovery" recipe: "reduces nonce reuse" is a preventive edge. DFS collects
   maximal simple paths that terminate at the goal concept.
4. **Advisory panel read** — each assembled recipe is routed through
   `app.reason_about(entry, "enables", goal, premises=…)`, folding the 18
   reasoning nodes into a consensus score recorded as `panel`.
5. **Math verification** (recovery goal only) — the reused-nonce recovery
   algorithm is checked on a concrete instance using the engine's own exact
   arithmetic (`app.ask(..., compute=True)`): for n=23, d=7, k=5, r=11 the two
   signature residues `s·k − h − r·d` are `0` and `−46 = −2·23`, both divisible
   by n, confirming the linear system recovers the key. (Modular inverse is
   avoided because the math node does not support `mod`; integer divisibility is
   used instead.)

## Running it across goals

```
python tools/research/ecdsa/propose_methods.py \
    output/ecdsakb/state output/ecdsa/methods ecdsakb \
    ["goal1;goal2;..."]
```

The goal set is parametrized (`DEFAULT_GOALS`). Each goal writes
`methods-<slug>.json`; a combined `methods-index.json` summarizes counts and
verification status.

### What different goals reveal

| Goal | Methods | What the graph surfaces |
|---|---:|---|
| private key recovery | 12 | full attack pipelines (nonce reuse, HNP via side-channel/fault, lattice, Pollard rho, Pohlig-Hellman, quantum build-up) |
| the discrete logarithm | 3 | the DL-solver sub-chains (Pohlig-Hellman, Pollard rho, Shor period-finding) |
| the hidden number problem | 9 | every leakage source that reduces to HNP |
| Shor's algorithm | 1 | the fault-tolerant quantum build-up chain |
| ECDSA security | 3 | **defensive** factors via `supports` edges (ECDLP hardness, deterministic nonces) — a defense recipe, not an attack |

The security goal is the key demonstration that polarity is respected: the same
machinery, pointed at a protective concept, yields *what strengthens* the scheme
rather than what breaks it.

## Honest limits

- These are **known** techniques recombined from public literature, not new
  cryptanalysis. secp256k1's prime order defeats Pohlig-Hellman and its large
  embedding degree defeats MOV; those chains are included for completeness and
  are not practical against secp256k1.
- Only the reused-nonce recipe is math-checked end to end; the others are
  structurally assembled and panel-annotated, not executed.
- Quality is bounded by the curated KB. Expanding the KB (with clean,
  single-fact, uniquely-named sentences) is the way to get more or better
  recipes.

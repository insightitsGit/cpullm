# Using CPU-LLM as a discovery engine: what it can and cannot generate

**A technical report on the open-problem discovery program.**
Scope: the *consumption* layer — how the engine's nodes and tools are driven — plus an independent
verification protocol. No engine internals were modified; this composes with parallel engine work.

---

## Abstract

CPU-LLM is a CPU-first **evidence** engine (not a generative language model): it answers from ingested
documents with citations, checks rules and arithmetic deterministically, and proposes cited hypotheses
labelled unverified. We asked a sharp question: **can it generate something genuinely novel?** We find a
precise answer. In **connection/empirical domains** it can produce novel, mechanism-grounded, testable
hypotheses — and we show this is reliable (held-out rediscovery), robust (survives a noisy knowledge
base), and domain-general (two unrelated diseases). In **mathematics** it cannot: the deliverable there is
a proof, not a recombination present in any corpus, and we report that as a negative result. Throughout,
the engine only *proposes*; an **independent oracle that imports none of the engine's code** does the
grading, so "novel" never silently becomes "true."

---

## 1. Thesis

A hypothesis counts as a *discovery* only if it is (i) **new** relative to a defined body of knowledge,
(ii) **grounded** in that knowledge, and (iii) **checkable** by something other than its author. An LLM
alone fails (ii) and (iii) for its own output: it cannot show which source licenses a claim, cannot prove
whether it is recombining or recalling training data, and — being generator *and* judge — marks its own
homework. Our thesis: CPU-LLM plus an independent oracle supplies exactly (i)–(iii) for the one kind of
novelty that fits an evidence engine — a **new connection across known facts** — and structurally cannot
supply it for mathematics.

## 2. Method

**Consumption data flow (driver only).** Six stages — frame → breadth retrieval (dense ∪ typed foundation
edges ∪ recursive) → multi-generator → 18-node grounded panel (condition binding) → novelty-aware re-rank
→ verification loopback → report. Specified in `docs/consumption-dataflow-design.md` and
`docs/spec-open-problem-discovery.md`; implemented in `tools/research/orchestrate_discovery.py`.

**The connection move (Swanson ABC).** If A–B and B–C are known but A–C is absent, emit A–C as a
candidate. In biomedicine this is literature-based discovery; it is the move math cannot use.

**Independent verification.** `tools/research/open_problems/independent_verify.py` imports **no** cpu_llm
(asserted at import). It re-derives from first principles — Collatz/Goldbach iteration, from-scratch
secp256k1 arithmetic for ECDSA nonce reuse, and an ABC re-check (novelty-vs-corpus + grounding +
external-validation table). It can **refute**: it rejects a fabricated "every odd > 5 is a sum of two
primes" with counterexample 11.

## 3. Results

### 3.1 Thesis: math vs connection domains
Across ECDSA/ECDLP, Collatz and Goldbach the engine recombined known results but produced no proof — the
deliverable does not exist in any corpus to retrieve or recombine. In biomedicine the deliverable *is* a
connection, which recombination + external validation can supply. This explains why results are weak in
math and strong elsewhere.

### 3.2 Held-out rediscovery (reliability)
Hide a known drug→disease link; measure whether the pipeline rediscovers it (`biomed_controls.py`).
**6/6 confirmed repurposings rediscovered, all ranked #1** (magnesium→migraine, fish oil→Raynaud's,
sildenafil→pulmonary hypertension, thalidomide→myeloma, aspirin→colorectal cancer, minoxidil→hair loss).
The negative control vitamin C→common cold bridges structurally but the oracle returns **REFUTED** — proof
that structure ≠ truth. (`output/open_problems/biomed_controls/REDISCOVERY.json`)

### 3.3 Robustness under noise
Contaminate each KB with distractors, sub-threshold decoys and one planted spurious bridge
(`biomed_noise.py`): **R1** true link still surfaces 6/6; **R2** true link outranks every spurious bridge
6/6; **R3** 0 of 33 spurious bridges falsely confirmed. Noise raises recall; ranking + the oracle hold
precision. (`output/open_problems/biomed_noise/ROBUSTNESS.json`)

### 3.4 Forward run — IPF
A genuine forward use (no agent→disease link in the KB). First illustrative (`biomed_forward.py`), then
**primary-sourced from PubMed with PMID provenance and a literature-gap novelty score**
(`pubmed_kb.py` / `pubmed_forward.py`). 35 attested edges; approved drugs pirfenidone + nintedanib
rediscovered 2/2 (internal controls); N-acetylcysteine (single mechanism) correctly does not bridge; six
forward candidates, every one `UNVALIDATED`, ranked by how little they are already studied (spironolactone
7 papers, simvastatin ~20 … rapamycin 158).

### 3.5 Second condition — ALS (generality)
Same pipeline, disease registry only (`pubmed_forward.py`). ALS: 23 attested edges; riluzole + edaravone
rediscovered 2/2; ceftriaxone (single mechanism) does not bridge; forward shortlist metformin / lithium /
memantine / minocycline / rapamycin, all `UNVALIDATED`, matching real ALS repurposing directions. No
retuning beyond the config. (`output/open_problems/biomed_pubmed_SUMMARY.json`)

## 4. Integrity contract

- The generator never certifies. An **independent** oracle (no engine import) grades every lead, and can
  refute.
- Every forward lead is stamped `UNVALIDATED: a research hypothesis; requires preclinical/clinical
  validation. Not medical advice.`
- Provenance survives: PubMed edges carry PMIDs; a co-occurrence attests *association*, not direction or
  causality — flagged for expert review.
- No automatic promotion of a hypothesis to fact. No user identity/email sent to NCBI.

## 5. Limitations & negative results

- **Mathematics is out of scope** for genuine novelty — reported honestly, not hidden.
- **100% rediscovery reflects clean/curated held-out KBs.** A real noisy corpus will not rediscover at
  100%; the PubMed edges are co-occurrence-attested, not causally verified.
- The ABC bridge is deliberately simple (≥2 shared neighbours). Its value is not the operator but the
  **guarantees around it**: determinism, provenance, provable novelty-vs-corpus, independent grading.
- These are **hypotheses for expert triage**, not clinical conclusions.

## 6. Reproducibility

| Artifact | Path |
|---|---|
| Consumption orchestrator | `tools/research/orchestrate_discovery.py` |
| Independent oracle (no engine import) | `tools/research/open_problems/independent_verify.py` |
| Held-out controls sweep | `tools/research/open_problems/biomed_controls.py` |
| Noise robustness sweep | `tools/research/open_problems/biomed_noise.py` |
| Forward run (illustrative) | `tools/research/open_problems/biomed_forward.py` |
| Forward run (PubMed, IPF) | `tools/research/open_problems/pubmed_kb.py` |
| Forward run (PubMed, multi-disease) | `tools/research/open_problems/pubmed_forward.py` |
| Evaluation log + all numbers | `output/open_problems/EVALUATION.md` |
| Specs | `docs/spec-open-problem-discovery.md`, `docs/consumption-dataflow-design.md` |

Run (PubMed access + the cached JSON make the forward runs deterministic):
```
python tools/research/open_problems/biomed_controls.py     # needs Postgres on 5433
python tools/research/open_problems/biomed_noise.py         # no DB
python tools/research/open_problems/pubmed_forward.py       # no DB; PubMed + cache
```

## 7. Conclusion

Can CPU-LLM generate something novel? **Yes — a new, grounded, independently-checkable connection** — and
we have shown this is reliable, robust and general in connection domains, while being honest that it cannot
do open mathematics. The engine proposes and ranks; a separate oracle decides what survives. That split is
what turns plausible text into an auditable research lead — and it is the part an LLM cannot provide for
its own output.

*Nothing in this report is medical advice. Forward candidates are unvalidated research hypotheses for
expert review against primary literature.*

# 50-topic engine-node discovery survey — findings

Drove the engine's own **Frontier** (screened + Deepen) and **conceptual_frontier** (synthetic/analogy)
over a real fetched corpus per topic (PubMed or arXiv, ~100 abstracts). No bridge, no hand seed edges —
the relations are extracted by the engine from the papers' prose. Per-topic logs + receipts live in each
`output/open_problems/survey50/<slug>/`; the table is `SUMMARY.md`.

## Where the engine works (field pattern)
The decisive variable is **relation edges per abstract** — how much reusable causal prose the literature
carries — and how many edges anchor on the topic.

| Field group | Typical edges/abstract | Hypotheses | Verdict |
|---|---|---|---|
| **Biomed / neuro / biology** (PubMed) | 1.3–2.0 | many (senolytics 40, metabolic 17, crop 17, gut–brain 8, antiviral 8) | **works** |
| **AI / ML** (arXiv) | 0.7–1.1 | mixed (hallucination 40 hyps/0 testable; cross-modal 6/1; data→capability 4) | **partial** |
| **Physics / materials / chemistry** (arXiv) | 0.4–0.7 | few (0–6; thermoelectric 1 testable) | **weak** |
| **Climate / earth / engineering / economics** | 0.4–0.8 | mostly 0–5 | **weak** |

This is the same signal as the ECDSA review: the engine needs a **dense, recombinable causal-mechanism
graph**. Biomedical/biological abstracts have it; mathematical/quantitative/results-oriented literatures
(physics, materials, crypto) do not, so Frontier finds few anchored edges to combine.

## The 11 testable cross-paper leads (engine-flagged `lead_status: testable`)
All are `UNVERIFIED_HYPOTHESIS`; each composes edges from ≥2 different papers. The interesting shape is a
mechanistic **antagonism or joint-constraint**, not mere co-variation.

Independent novelty check (separate PubMed co-occurrence) on the strongest:

| Lead | Topic | Premise co-occurrence | Reading |
|---|---|---|---|
| **PARP10 + IgLec variants may jointly constrain viral replication** | antiviral | PARP10+IgLec = **0**; PARP10+viral replication = 4 | grounded premises, **novel combination** |
| **high sodium + hyperglycemia may jointly drive VSMC senescence (compounding)** | senolytics | triple co-occurrence = **0** | grounded premises, **novel combination** |
| mitochondrial damage from chemo may be offset by melatonin (MLT) | metabolic/cognition | melatonin+chemo+mitochondrial = **46** | already well-studied — *not* novel |
| bandstructure × bridge length interact on thermoelectric ZT | thermoelectric | — | plausible materials lead |
| 7 further leads (crop drought×nutrient, cross-modal, gut–brain, metabolic co-variation) | various | — | mostly co-variation; lower priority |

**Two genuinely-uncombined, grounded, testable leads surfaced** (PARP10/IgLec; high-sodium/hyperglycemia) —
the same pattern as the biomed IL-37/RGS20 result: each premise is published, the *combination* is absent.

## Honest status
- These are **hypotheses for expert triage**, not findings; premises are often single studies; novelty is at
  the *combination* level only. Not medical/clinical advice.
- "Novelty" here = zero literature co-occurrence of the combined terms; it does **not** establish the
  mechanism is real or directional — that needs the lab.
- The survey's main result is the **map**: the engine's discovery nodes produce grounded, cited, sometimes
  genuinely-novel combination hypotheses in mechanism-dense biomedical/biological fields, thin results in
  AI, and little in physics/materials/crypto — a reproducible statement of where the tool applies.

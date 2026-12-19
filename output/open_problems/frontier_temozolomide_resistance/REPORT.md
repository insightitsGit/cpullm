# Frontier-node discovery run — temozolomide resistance in glioblastoma

**Correct use of the engine's own nodes.** Earlier runs hand-built seed edges and a Python ABC bridge. This
run instead drives the engine's real **Frontier** route over a real ingested literature corpus: the engine
extracts typed relations *from the abstract prose itself*, enumerates relation combinations, filters each
through abductive → deductive → pre-thinker, ranks `UNVERIFIED_HYPOTHESIS` entries, and attaches a
Deepen-style check (lead_status + falsification test). The relations come from the papers, not from me.

**Pipeline** (`tools/research/open_problems/frontier_discovery.py`): PubMed `esearch`+`efetch` → 150 abstracts
ingested as PMID-named `SourceDocument`s → `ask("Frontier: temozolomide resistance.", frontier={"screen":
true, "deepen_top": 5, ...})`. No user identity sent to NCBI.

**Engine diagnostics:** 150 abstracts, 233 relation edges extracted (spaCy `en_core_web_lg`), 103 scoped to
topic, 809 candidate combinations generated, filtered to **40 hypotheses** (abductive 336 → deductive 336 →
pre-thinker 187 → ranked/deduped 40). Full receipt: `frontier_raw.json`.

## Headline lead — flagged `testable` by the engine, and cross-paper

> **"The increase in temozolomide resistance from IL-37 may be offset by RGS20."**

- **Premise A** — `pmid42290671`: *"IL-37 drives temozolomide resistance in glioblastoma via MAPK pathway activation."*
- **Premise B** — `pmid41315804`: *"RGS20 reduces glioma stemness and temozolomide resistance by intrinsically inhibiting the WNT/β-catenin signaling pathway."*
- **Engine scores:** source_support 0.80, deductive_relevance 0.77, novelty 0.60; `lead_status: testable`.
- **Engine-generated falsification test:** *"Measure temozolomide resistance where both IL-37 and RGS20 vary
  independently. The hypothesis fails if the effect of one does not shrink when the other is present."*
- **Engine-stated assumption:** each cited relation holds in the same setting and the effects carry across the
  shared term (TMZ resistance).

### Independent novelty check (not using the engine)
Direct PubMed co-occurrence, done separately:

| Query | Papers |
|---|---|
| `IL-37 AND RGS20` | **0** |
| `IL-37 AND RGS20 AND glioblastoma` | **0** |
| `IL-37 AND temozolomide` | 1 (the source) |
| `RGS20 AND temozolomide` | 1 (the source) |

**IL-37 and RGS20 have never appeared in a paper together.** Each premise is published (so the lead is
*grounded*, not hallucinated), but the *bridge* — that RGS20 inhibition of the WNT/β-catenin axis could
counteract IL-37/MAPK-driven TMZ resistance — is **absent from the literature**. This is the Swanson
literature-based-discovery pattern, produced by the engine's own Frontier node from real abstracts.

## Other engine-flagged leads
- `contested_tension`: "development of resistance and resistance mechanisms may jointly constrain TMZ clinical
  efficacy, so relieving one may shift the bottleneck" — the engine flags a tension to resolve before testing.
- `contested_tension`: "blood–brain barrier and resistance mechanisms may jointly constrain efficacy of
  existing treatments" — the BBB/resistance double-bottleneck.
- `needs_review`: "dysregulated ncRNA expression and MDM subtype may jointly drive TMZ resistance."
- 25 convergent/divergent co-variation leads (lead_status unset) and 11 `needs_semantic_resolution` — lower
  priority; they restate shared-hub co-occurrence rather than a directed mechanism.

## Honest status
- This is a **hypothesis**, not a finding. Both premises are single-study results; the combination needs
  wet-lab validation (co-vary IL-37 and RGS20 in GBM lines; measure TMZ IC50).
- The novelty is real at the *combination* level (0 co-occurrence) and grounded at the *premise* level
  (real PMIDs, exact quotes) — the honest best case for literature-based discovery.
- Value proven here: driving the engine's actual Frontier/Deepen nodes over real literature yields grounded,
  cited, testable, genuinely-uncombined hypotheses — the thing the earlier hand-built bridge could not do.
- All entries are `UNVERIFIED_HYPOTHESIS`, `promotion: blocked`. Not medical advice.

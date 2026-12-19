# 50 open-problem topics for hypothesis generation (non-math, connection-shaped)

A candidate list of real-world open problems where CPU-LLM's **Frontier / discovery / cross-domain** nodes
can generate *novel, grounded, testable hypotheses* — the kind of output we validated (held-out
rediscovery 6/6, noise-robust, independently graded). These are **not** math problems (where the engine
cannot help); each is a domain where a *new connection* is itself a contribution.

### Selection criteria (every topic satisfies all five)
1. **Connection-shaped** — answerable by "A–B and B–C known ⇒ A–C candidate", or by transferring a
   mechanism across domains. 2. **Literature-rich** — enough published facts to build a grounded KB.
3. **Testable / falsifiable** — a concrete experiment or check can follow. 4. **Non-math** — deliverable is
   a hypothesis, not a proof. 5. **Novelty-measurable** — we can score prior-literature gap to flag the
   under-explored.

### How each would be run
Build a KB (ideally from primary sources with provenance) → Frontier/discovery + ABC/cross-domain bridges →
novelty-aware re-rank → **independent oracle** (no engine import) → flag under-explored, grounded leads for
expert triage. **All outputs are UNVALIDATED research hypotheses, not conclusions.** Items marked ⚠ are
high-risk/controversial (causal confounding, safety, or contested fields) and need extra care.

---

## A. Therapeutics & drug repurposing
1. **Repurposing approved drugs for neglected/rare diseases** — shared-mechanism bridges to conditions with no therapy.
2. **Synergistic drug combinations in cancer** — pairs hitting non-overlapping resistance pathways.
3. **Gut-microbiome metabolite → host pathway → disease** links (metabolite–disease bridges).
4. **Non-antibiotic drugs with antibacterial side-mechanisms** for antimicrobial resistance.
5. **Food/nutraceutical compound → molecular target → chronic disease** links.
6. **Shared mechanisms across comorbid diseases** (e.g., depression–inflammation–cardiometabolic).

## B. Neuroscience & aging
7. **Shared proteostasis mechanisms across neurodegenerations** (ALS/FTD/Alzheimer) → common targets.
8. **Senolytic pathway overlap across aging tissues** → new senotherapeutic targets.
9. **Sleep → glymphatic clearance → neurodegeneration** mechanistic bridges.
10. **Gut/immune → CNS signaling axes** in psychiatric disorders.
11. **Metabolic/bioenergetic modulators for cognitive decline** via shared ATP/mitochondrial pathways.

## C. Physics & materials
12. **Ambient-pressure superconductor families** via structural/electronic-analogy bridges.
13. **Thermoelectrics**: composition → band-structure feature → ZT performance links.
14. **Solid-state battery electrolytes** via ionic-conduction mechanism analogy.
15. **Photocatalysts for water splitting** from bandgap/active-site bridges.
16. **Metamaterials**: transfer a mechanism across acoustic/optical/elastic domains (cross-domain).
17. **Topological material candidates** from symmetry → property bridges.

## D. Chemistry & catalysis
18. **Single-atom catalysts for CO₂ reduction** — catalyst → mechanism → target-transformation links.
19. **Green-solvent substitutions** via property-matching bridges (replace toxic solvents).
20. **Enzyme promiscuity**: enzyme → non-natural substrate activity for biocatalysis.
21. **MOF/COF candidates for selective gas capture** via pore-chemistry bridges.
22. **Reaction-condition transfer** across analogous catalytic systems.

## E. Climate, energy & environment
23. **Carbon-capture sorbents** via adsorption-mechanism bridges.
24. **Enhanced-weathering minerals for CO₂ drawdown** (mineral–reactivity–sequestration links).
25. **Microbial/enzymatic plastic degradation** via substrate–mechanism bridges.
26. **Grid-scale storage chemistries** from redox-couple property bridges.
27. ⚠ **Climate tipping-element couplings** (teleconnection bridges) — strong confounding; hypothesis-only.

## F. Biology, genomics & agriculture
28. **Gene → pathway → phenotype for crop stress resilience** (drought/salinity).
29. **Host–pathogen protein-interaction bridges** → novel antiviral targets.
30. **Synthetic-lethality partners in cancer** from pathway-dependency bridges.
31. **Regulatory-element / CRISPR off-target function** from sequence-feature bridges.
32. **Microbiome consortium design** via metabolic cross-feeding bridges.

## G. AI / ML itself
33. **Transfer of optimization/regularization tricks across architectures** (method bridges).
34. **LLM hallucination**: failure-mode → root-cause → mitigation mechanism maps.
35. **Neuro-inspired mechanism → ML architecture** hypotheses (e.g., predictive coding → training objective).
36. **Data-curation strategy → capability** links from scaling-literature bridges.
37. **Interpretability**: circuit/feature → behavior (capability) bridges.
38. **Cross-modal architecture transfer** (a vision mechanism → sequence modeling).

## H. Engineering & technology
39. **Biomimetic design transfer** (biological mechanism → engineering solution).
40. **Predictive maintenance**: failure-mechanism analogies across infrastructure types.
41. **Additive manufacturing**: process → microstructure → property links for alloys.
42. **Sensor-fusion mechanism transfer** across application domains.

## I. Earth, space & environmental science
43. **Exoplanet biosignatures**: molecule co-occurrence → false-positive-discrimination bridges.
44. **Mineral-exploration vectoring** from geochemical-association bridges.
45. **Space-weather → infrastructure-impact** mechanism links.
46. ⚠ **Multi-signal earthquake precursors** — contested field; treat strictly as hypothesis.

## J. Public-health, economics & social systems
47. **Policy intervention → mechanism → outcome transfer** across domains (what worked in X, for Y). ⚠ causal.
48. **Epidemic intervention combinations** from mechanism bridges.
49. **Systemic-risk propagation** in supply chains / finance (fragility bridges). ⚠ causal.
50. **Mechanism-matched behavioral interventions** transferred across health behaviors.

---

## Picking the first targets
Best early bets = literature-rich **and** connection-shaped **and** where under-explored grounded links are
plausible: drug/target repurposing for **neglected diseases** (#1), **synthetic lethality** (#30),
**thermoelectrics/battery electrolytes** (#13/#14), **enzyme promiscuity** (#20), and **AI method transfer**
(#33) — the last being fully in-house to validate end-to-end without wet-lab dependence.

**Honesty for any resulting paper.** Publishability requires (a) KBs built by *automated, provenance-kept
extraction* (not hand-curation), (b) a **baseline comparison** against an existing literature-based-discovery
system, and (c) independent verification of every surfaced lead. The contribution is the *validated,
auditable method + the shortlist*, framed as hypotheses for expert follow-up — never as settled findings.

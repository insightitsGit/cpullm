# Valuable leads — engine-generated, Deepened, novelty-checked

**Status: UNVERIFIED RESEARCH HYPOTHESES for expert triage. Not findings. Not medical advice.**

> **Web-verification pass (2026-12-19) — read this first.**
> A manual web/literature check was run on the two leads after the automated
> novelty score. Result:
> - **Lead 1 (PARP10 + IgLec) is REJECTED.** The engine's "IgLec variants" is the
>   **arthropod/decapod** (crab & crayfish) immunoglobulin-lectin family (PMID
>   42801657), acting via non-coding RNA; PARP10 (PMID 42934229) is a **mammalian**
>   enzyme. The zero co-occurrence is a *false novelty* — the terms don't co-occur
>   because they belong to different organisms, so the proposed single-system 2×2 is
>   biologically incoherent. Not publishable.
> - **Lead 2 (high sodium + hyperglycemia → NFAT5 → VSMC senescence) SURVIVES** as a
>   hypothesis/perspective. Each arm is established in the literature (high-salt→NFAT5→
>   VSMC senescence: *Cell. Signal.* 2026 + a 2025 replication, KRN5 probe; high
>   glucose activates NFAT5/TonEBP; hyperglycemia→VSMC senescence in diabetic
>   atherosclerosis), but **no published study tests the combined salt+glucose
>   senescence model or glucose→NFAT5→senescence directly** (confirmed by an extended
>   web search). Coherent, unstudied convergence; ready probe (KRN5). Publishable as a
>   hypothesis, NOT a discovery claim.
>
> **Lesson:** zero-co-occurrence novelty is necessary but not sufficient. The engine
> cannot distinguish "unstudied because nobody connected two real same-system things"
> (lead 2) from "unstudied because the pairing is a cross-organism category error"
> (lead 1). A human plausibility filter is required, and was applied here.

Every lead below was produced by the CPU-LLM engine's own discovery nodes
(**Frontier** → **Deepen**) running over a real primary-sourced literature corpus
(PubMed abstracts fetched per topic, ~100 each). No hand-written seed edges, no
Python bridge: the engine parsed the prose, extracted typed relations, enumerated
and screened the combinations, and attached the test plan. Each premise is quoted
from a real source. The *combination* is what is proposed as novel.

"Novel" here means **zero prior literature co-occurrence of the combined terms**,
measured by an independent PubMed check that imports none of the engine code
(`tools/research/open_problems/independent_verify.py`). Zero co-occurrence does
**not** establish the combination is true or important — only that it appears not
to have been studied together. Premises are frequently single studies. These are
candidates to hand to a domain expert, nothing more.

Generator ≠ judge: the engine proposes; a separate oracle scores novelty; a human decides.

---

## Lead 1 — PARP10 and IgLec variants may jointly constrain viral replication

- **Field:** antiviral host-restriction factors
- **Engine path:** Frontier anchor `viral replication` (40 screened hypotheses) → Deepen
- **Lead status (engine):** `testable`
- **Receipt:** `output/open_problems/survey50/antiviral_targets/DEEPEN.json`

**Hypothesis (verbatim from engine):**
> mono-ADP-ribosyltransferase PARP10 and protein-coding IgLec variants may jointly
> constrain viral replication, so relieving one may shift the bottleneck to the other.

**Evidence for each link (Deepen, both `supported`, with citations):**

| Link | Relation | Source quote | Source |
|---|---|---|---|
| PARP10 → viral replication | constrains | "mono-ADP-ribosyltransferase PARP10 restricts viral replication by forming biomolecular condensates via multivalent interactions among its structured domains." | PMID 42934229 |
| IgLec variants → viral replication | constrains | "Protein-coding IgLec variants restrict viral replication by inducing antimicrobial peptide expression." | PMID 42801657 |

**Confounders the engine pulled from the same corpus** (other things the sources say
also restrict viral replication — must be controlled): additional intrinsic restriction
mechanisms (apoptosis/autophagy/RNAi/stress granules; PMID 42846770), host redox
homeostasis (PMID 42628590), GSK3 inhibition (PMID 42813780), LYN (PMID 43070023),
MARCH8 (PMID 42556151), MAVS (PMID 42808786).

**Engine test plan:** 2×2 factorial — manipulate {PARP10, IgLec variants}, measure
{viral replication}, control for the six confounders above. (Prediction: if the two
act on independent bottlenecks, knocking out both is super-additive; if one is
downstream, relieving it shifts the rate-limit to the other.)

**Independent novelty:** PARP10 + IgLec co-occurrence in PubMed = **0**;
PARP10 + viral replication = 4. → Grounded premises, novel combination.

**Honest caveats:** IgLec restriction here is from one study; PARP10's mechanism is
NAD⁺-dependent, which couples it to lead 1b below; "IgLec variants" is a broad term
that an expert must resolve to specific genes before any assay.

### Lead 1b (variant surfaced in same run) — IgLec variants and NAD⁺ reduction
> protein-coding IgLec variants and reduction of NAD⁺ may jointly constrain viral replication.

Both links `supported` (IgLec: PMID 42801657; NAD⁺: "the antiviral effects of PARP10
require both its catalytic activity and NAD⁺ regulation … while reduction of NAD⁺
potentiates …", PMID 42934229). Same 2×2 plan and confounder set. **Note:** the NAD⁺
arm is mechanistically downstream of PARP10, so this is partly a restatement of
lead 1 rather than a fully independent combination. Lower priority.

---

## Lead 2 — High dietary sodium and hyperglycemia may compound to drive VSMC senescence

- **Field:** vascular aging / senolytics
- **Engine path:** Frontier anchor `cellular senescence` (40 screened hypotheses) → Deepen
- **Lead status (engine):** `testable`
- **Receipt:** `output/open_problems/survey50/senolytic_targets/DEEPEN.json`

**Hypothesis (verbatim from engine):**
> high sodium and hyperglycemia may jointly drive VSMC [vascular smooth muscle cell]
> senescence, and their effects may compound.

**Evidence for each link (Deepen, both `supported`, with citations):**

| Link | Relation | Source quote | Source |
|---|---|---|---|
| high sodium → VSMC senescence | increases | "We found high sodium accelerated vascular aging and VSMC senescence, accompanied by a marked upregulation and nuclear activation of NFAT5." | PMID 42248278 |
| hyperglycemia → VSMC senescence | increases | "…the pathobiological routes through which hyperglycemia drives VSMC senescence, including oxidative stress, DNA damage, mitochondrial dysfunction, and metabolic reprogramming." | PMID 43032054 |

**Confounders the engine pulled from the corpus:** aberrant p53/FOXO1-ANGPTL4/miRNA
signaling (PMID 42518074), bidirectional metabolic-stress↔senescence coupling
(PMID 42635622), and the need for multiparameter cell-type-resolved senescence
criteria rather than a single marker (PMID 43032301).

**Engine test plan:** 2×2 factorial — manipulate {high sodium, hyperglycemia}, measure
{VSMC senescence} with multiparameter markers, controlling for the above. The
engine flagged *compounding* specifically: the testable question is whether the
combined effect exceeds the sum of each stressor alone (an interaction term), with a
candidate shared mediator (NFAT5/osmotic–metabolic stress) for an expert to probe.

**Independent novelty:** high-sodium + hyperglycemia + VSMC-senescence triple
co-occurrence in PubMed = **0**. → Grounded premises, novel combination.

**Honest caveats:** both diabetes and high-salt vascular damage are individually
heavily studied; the untested piece is specifically their *interaction on VSMC
senescence*. The sodium link is one study; NFAT5 as the shared node is inference, not
established.

---

## Lead 3 (headline biomed case, earlier run) — IL-37 / RGS20 in temozolomide resistance

- **Field:** glioblastoma chemoresistance
- **Engine path:** Frontier anchor `temozolomide resistance` (103 scoped edges → 40 hypotheses)
- **Receipt:** `output/open_problems/frontier_temozolomide_resistance/{frontier_raw.json,REPORT.md}`
- **Difference from leads 1–2:** this one has a full Frontier receipt but was *not*
  re-run through Deepen in the survey50 structure; see REPORT.md for its screened
  citations. Included here because it is the clearest demonstration of the
  mechanism-anchor lesson (label "glioblastoma" → 0 hypotheses; mechanism
  "temozolomide resistance" → 40).

See `output/open_problems/frontier_temozolomide_resistance/REPORT.md` for the full
IL-37/RGS20 writeup, screened citations, and the anchoring post-mortem.

---

## What is NOT novel (correct negative — the check working)

The same pipeline surfaced **melatonin may offset chemo-induced mitochondrial damage**
(metabolic/cognition topic). The independent check found melatonin + chemo +
mitochondrial co-occurrence = **46** papers. The engine's own novelty review and the
external oracle both correctly declined to call it novel. This is the control that
shows the novelty filter is not rubber-stamping everything.

---

## Reproduce

```bash
# PARP10/IgLec (antiviral) and sodium/hyperglycemia (senolytic) Deepen receipts:
python tools/research/open_problems/deepen_leads.py antiviral_targets
python tools/research/open_problems/deepen_leads.py senolytic_targets sodium

# independent novelty check (imports no engine code):
python tools/research/open_problems/independent_verify.py
```

Corpora, Frontier receipts, and Deepen receipts are committed under
`output/open_problems/survey50/<slug>/`.

---

## Scope and limits (read before citing)

1. These are **UNVERIFIED_HYPOTHESIS** objects. The engine labels them so; this
   dossier does too. Nothing here is promoted to fact.
2. Novelty = zero literature co-occurrence of the combined terms. It does not prove
   the combination is real, causal, or clinically useful.
3. Premises are often single studies. An expert must resolve broad terms
   ("IgLec variants") to specific entities and judge source quality before any assay.
4. No autonomous consequential clinical action is implied or recommended. These are
   leads for a human researcher to triage.
5. The pipeline works in mechanism-dense biomedical/biological literature; it returns
   thin or empty results in math/implementation and sparse-causal-prose fields
   (see `output/open_problems/survey50/FINDINGS.md` and `ECDSA-ENGINE-REVIEW.md`).

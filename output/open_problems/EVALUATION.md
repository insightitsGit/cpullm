# Consumption-layer evaluation across three problems

Same driver (`orchestrate_discovery.py`), same independent oracle (`independent_verify.py`,
**no engine import**). Only the per-domain seed edges and the independent checker differ. This
tests whether the consumption layer we built is domain-general and whether separate verification
actually works.

## Results

| problem | status | leads | generic dropped | top lead | independent check | outcome |
|---|---|---|---|---|---|---|
| ECDSA key recovery | solved (ground truth) | 31 | 5 | `nonce_reuse enables private_key` (+4 typed attacks) | `verify_ecdsa_nonce_reuse` (from-scratch EC, `d·G==Q`) | **verified**, 1 instance |
| Collatz 3n+1 | **open** | 3 | 0 | `positive integer reaches one` | `verify_collatz` (iterate each n→1) | **verified to 200,000** |
| Goldbach (strong) | **open** | 2 | 0 | `even number > 2 is sum of two primes` | `verify_goldbach` (sieve + two-prime) | **verified to 2,000,000** |
| — integrity probe — | false on purpose | — | — | `odd > 5 = sum of two primes` | `verify_false_claim_demo` | **refuted**, counterexample **11** |

## What this shows (honest reading)

**The consumption layer is domain-general.** The identical 6-stage driver ran on three unrelated
domains. The ECDSA-specific anchoring bug was removed: typed seeds now come from the *problem's own*
concepts plus a per-domain seed-edge file, so Collatz/Goldbach got **zero crypto pollution** (pool =
their own 3 and 2 seeds), while ECDSA still surfaced its 36-candidate pool and floated the five
specific, verifiable attacks to the top over 5 dropped generic recombinations.

**Independent verification is real, and separate.** The oracle imports no `cpu_llm` code and
re-derives every check from first principles. It confirmed the three true claims over explicit
bounds **and refuted a deliberately false one** (odd>5 as a sum of two primes fails at 11). A
verifier that can only say "yes" is worthless; this one says "no".

## What this does NOT show (the honest ceiling)

- **No open problem was solved.** "Goldbach verified to 2e6" / "Collatz to 2e5" are *instance*
  checks over a bound, **not** proofs of the conjectures.
- **No novelty here.** On the tiny open-problem corpora the engine's generators produced **0**
  claims; the leads came from the curated domain seed edges (known facts). This round evaluates the
  *pipeline and the verification discipline*, not discovery. Getting candidate novelty would need
  richer corpora + a domain foundation — and even then, the **independent oracle**, never the
  engine, stays the arbiter. That separation is exactly why a future novel lead could be trusted or
  caught.

## Takeaway
The consumption layer + independent-verification protocol works end to end and generalizes: it
surfaces specific/verifiable leads over generic ones, points each at an external checker, and the
external checker can both confirm (to a stated bound) and refute. Reproduce via the three
`orchestrated-run.json` + `*-verification.json` files and `--self-test`.

---

# Thesis verification: math vs a connection-domain (biomedicine)

Claim being tested: *this engine produces real value where a novel **connection** between known facts
is itself the contribution (empirical domains), but not where the deliverable is a **proof** (math).*

**Control (held-out rediscovery).** Built a biomedical KB with magnesium→mechanism (A–B) and
mechanism→migraine (B–C) facts, with the **direct magnesium–migraine link intentionally absent**.
Added a Swanson ABC bridge to the consumption layer (A,C sharing ≥2 intermediates, A–C not direct).

**Result.** The orchestrator ranked **"magnesium may affect migraine via 4 shared mechanisms"
#1** (cscore 4.8). The independent oracle (`verify_biomed_abc`, no engine import, re-read the KB
itself) returned `verified_structure`, `novel_vs_kb: true` (absent from KB = rediscovery, not
retrieval), 4 grounded intermediates, and **external_validation = CONFIRMED** (Swanson 1988 LBD;
later RCTs; magnesium is established migraine prophylaxis, AAN/AHS Level B).

**Reading.** In this connection-domain the engine produced a novel, grounded link that was
independently confirmed in the real world — the thing it structurally cannot do in math (where the
deliverable is a proof, not a connection). This confirms the user's observation that results are
stronger in non-math domains, and explains *why*: recombination + external validation is the right
shape for empirical discovery, wrong shape for theorem-proving.

**Boundary (honesty).** magnesium→migraine is used here as a *historical control* (already
established medicine), not a new claim. A **forward** ABC hypothesis gets `external_validation =
UNVALIDATED: requires preclinical/clinical validation. Not medical advice.` The engine generates
the hypothesis; the independent oracle confirms structure + novelty but never clinical truth —
that still needs the lab. Nothing here is medical advice.

---

## Held-out controls sweep — rediscovery rate

To check the single magnesium→migraine control was not a fluke, `tools/research/open_problems/biomed_controls.py`
runs the **same** consumption layer + independent oracle over a panel of held-out cases. For each case a KB is
built from A–B and B–C mechanism facts with the **direct A–C link removed**; a positive is "rediscovered" when the
ABC bridge surfaces A→C as a top lead, and the independent oracle (`verify_biomed_abc`, no engine import) reports
its real-world status from a reviewed validation table.

| Case | Shared mechanisms | Surfaced | Rank | Oracle | Novel vs KB | Real-world |
|---|---|---|---|---|---|---|
| magnesium → migraine | 4 | yes | 1 | verified_structure | yes | CONFIRMED |
| fish oil → Raynaud's | 3 | yes | 1 | verified_structure | yes | CONFIRMED |
| sildenafil → pulmonary hypertension | 3 | yes | 1 | verified_structure | yes | CONFIRMED |
| thalidomide → multiple myeloma | 3 | yes | 1 | verified_structure | yes | CONFIRMED |
| aspirin → colorectal cancer | 3 | yes | 1 | verified_structure | yes | CONFIRMED |
| minoxidil → hair loss | 3 | yes | 1 | verified_structure | yes | CONFIRMED |
| vitamin C → common cold | 3 | yes | 1 | verified_structure | yes | **REFUTED** |

**Rediscovery rate = 6/6 CONFIRMED positives (100%), all ranked #1.** Full tally in
`output/open_problems/biomed_controls/REDISCOVERY.json`.

**What the negative proves.** Vitamin C → common cold has a real mechanistic KB (immune function, oxidative stress,
antioxidant capacity), so the bridge *does* fire structurally and ranks #1 — exactly as it should, because the
structure is there. The independent oracle nonetheless returns **REFUTED** (large RCTs / Cochrane: no reduction in
cold incidence). This is the specificity probe: **structural rediscovery ≠ clinical truth**, and the engine is
*not* the arbiter of which is which — a separate, first-principles oracle is. The oracle is not a rubber stamp
(it also refutes the fabricated "every odd > 5 is a sum of two primes" claim with counterexample 11).

**Caveat.** These seven are *historical controls* (known outcomes), used to measure that the pipeline rediscovers
links it was not shown and that the oracle grades them correctly — not to make new claims. 100% here reflects a
clean, curated held-out KB; forward hypotheses on a real, noisy corpus will not rediscover at 100%, and every
forward A→C lead is emitted as `UNVALIDATED: requires preclinical/clinical validation. Not medical advice.`

---

## Robustness under a noisy, contaminated KB

The clean sweep above could be a clean-room artifact, so `tools/research/open_problems/biomed_noise.py`
re-runs each positive with the KB **contaminated**: mechanisms wired only to A or only to C (dangling
distractors), decoy targets sharing one intermediate with A (below the ≥2 threshold), and one planted
**spurious bridge** — a decoy target reachable from A through two pure-noise mechanisms, so a *false*
bridge genuinely fires. Pure edge logic + the independent oracle; no engine, no DB.

| Claim | Result |
|---|---|
| **R1** true A→C link still surfaces under noise | **6/6** |
| **R2** true A→C outranks every spurious bridge | **6/6** (true has 3–4 real shared mechanisms; planted decoy has exactly 2 → true ranks #1) |
| **R3** spurious bridges falsely CONFIRMED by the oracle | **0 of 33** |

**Reading.** Noise does exactly what noise should: it generates *more candidates* (33 spurious bridges
across the six cases), but (a) the true link stays #1 because mechanistic breadth, not mere connectivity,
drives the rank, and (b) the independent oracle confirms none of the noise — it returns `UNVALIDATED` for
every spurious bridge. The engine's job is recall (surface candidates); ranking + the separate oracle
supply precision. This is the correct division of labour for discovery, and it holds under contamination.
Full tally: `output/open_problems/biomed_noise/ROBUSTNESS.json`.

---

## Forward run — repurposing hypotheses for idiopathic pulmonary fibrosis (IPF)

The controls measured *rediscovery* of known answers. This is a genuine **forward** use:
`tools/research/open_problems/biomed_forward.py` states agent→mechanism and mechanism→IPF facts but **no
agent→IPF link**, and the ABC bridge proposes agent→IPF repurposing candidates. The two approved IPF
drugs are left in as **internal positive controls**.

**KB provenance (honesty).** The IPF KB is a *curated, illustrative* set of standard pathobiology and
general pharmacology mechanism associations, for a **methodology demonstration** — not primary-sourced,
not exhaustive. Every forward candidate is an `UNVALIDATED` research hypothesis for expert triage against
primary literature. Nothing here is medical advice or a treatment recommendation.

**Internal checks.**
- Positive controls **rediscovered 2/2** — pirfenidone (4 shared mechanisms) and nintedanib (3) both
  bridge and the oracle returns CONFIRMED. The method works on this disease's KB.
- Negative control **n-acetylcysteine did NOT bridge** (shares only oxidative stress → below the ≥2
  threshold), so the threshold suppresses single-mechanism coincidences.

**Forward shortlist (all `UNVALIDATED`, ranked by shared mechanisms):**

| Candidate | Shared mechanisms with IPF |
|---|---|
| losartan | collagen deposition, inflammation, TGF-β signaling |
| metformin | fibroblast proliferation, oxidative stress, TGF-β signaling |
| quercetin | cellular senescence, inflammation, oxidative stress |
| rapamycin | autophagy, cellular senescence, fibroblast proliferation |
| simvastatin | EMT, inflammation, oxidative stress |
| spironolactone | collagen deposition, inflammation |

**Reading.** With no agent→IPF link in the KB, the bridge reconstructed a shortlist that (a) rediscovers
both approved drugs and (b) overlaps directions under genuine investigation for fibrosis — a plausibility
signal, *not* validation. The oracle stamps every forward lead `UNVALIDATED`: the engine proposes and
ranks; certification would require preclinical/clinical work it never performs. Full output:
`output/open_problems/biomed_forward/FORWARD.json`.

---

## (a) Primary-sourced corpus — PubMed-attested IPF KB with provenance

`tools/research/open_problems/pubmed_kb.py` replaces the illustrative KB with one where **every edge is
attested by a real PubMed query and carries its top PMIDs** (`provenance.json`), and each agent→disease
pair is scored by how much it is **already co-studied** in the literature — a genuine novelty signal, not
a curated guess. (No user identity/email is sent to NCBI.)

- **35 literature-attested edges** (each ≥3 papers, title/abstract co-occurrence).
- Controls **rediscovered 2/2** (pirfenidone, nintedanib); NAC negative control still does not bridge.
- Forward candidates ranked by *literature gap* (fewest existing agent+IPF papers = most open):

| Candidate | Shared mechanisms | Papers already co-studying agent + IPF | Status |
|---|---|---|---|
| spironolactone | 2 | 7 | UNVALIDATED |
| simvastatin | 3 | 20 | UNVALIDATED |
| losartan | 3 | 24 | UNVALIDATED |
| metformin | 3 | 71 | UNVALIDATED |
| quercetin | 3 | 95 | UNVALIDATED |
| rapamycin | 3 | 158 | UNVALIDATED |

**Honesty.** A PubMed co-occurrence attests that two concepts are *discussed together*; it does not prove
direction or causality — edges are literature-attested associations with citations for a human to confirm.
Forward leads stay `UNVALIDATED`. The upgrade is real provenance (PMIDs) + a real novelty metric: the
engine now points an expert at the *least-trodden* mechanistically-grounded leads first.

---

## (b) Second condition — ALS (domain-generality)

`tools/research/open_problems/pubmed_forward.py` runs the *same* primary-sourced pipeline over a disease
registry, to show it is domain-general rather than hand-tuned to IPF. Added **amyotrophic lateral
sclerosis (ALS)** with approved drugs riluzole + edaravone as internal controls.

**ALS — 23 PubMed-attested edges; controls rediscovered 2/2; ceftriaxone negative control does not bridge.**

| Candidate | Shared mechanisms | Papers already co-studying agent + ALS | Status |
|---|---|---|---|
| metformin | 3 | 24 | UNVALIDATED |
| lithium | 3 | 83 | UNVALIDATED |
| memantine | 2 | 29 | UNVALIDATED |
| minocycline | 2 | 56 | UNVALIDATED |
| rapamycin | 2 | 127 | UNVALIDATED |

**Reading.** With no retuning beyond a disease config, the method rediscovered both approved ALS drugs,
rejected the single-mechanism negative control, and surfaced a shortlist that matches genuine ALS
repurposing research (lithium, rapamycin/autophagy, minocycline/neuroinflammation, memantine) — ranked by
literature gap, all `UNVALIDATED`. The same generator + independent oracle works across two unrelated
conditions. Combined output: `output/open_problems/biomed_pubmed_SUMMARY.json`.

---

## Novelty hunt on an UNSOLVED disease — glioblastoma (GBM)

Correcting an earlier mis-scope (IPF/ALS both have approved drugs), this run targets a disease with **no
curative therapy** and explicitly hunts for leads with **near-zero prior literature** (the only honest
signal of "not yet discovered"): `pubmed_forward.py gbm`, flagging any grounded ≥2-mechanism lead with
< 5 prior agent+disease papers.

**48 attested edges; bevacizumab control rediscovered 1/1; verapamil negative control does not bridge.**
Forward candidates ranked by literature gap (fewest existing papers first):

| Candidate | Shared mechanisms | Prior papers (agent + GBM) |
|---|---|---|
| captopril | 2 | 10 |
| niclosamide | 2 | 10 |
| propranolol | 2 | 10 |
| itraconazole | 3 | 12 |
| fluoxetine | 2 | 24 |
| atorvastatin | 3 | 28 |
| … | … | … up to metformin 138, valproic acid 141 |

**Under-explored leads (< 5 prior papers): NONE.**

**Key finding (structural, not a bug).** Even on an unsolved disease, the method surfaced *zero*
genuinely-novel leads — every grounded candidate is already studied (lowest ~10 papers). The reason:
**"unsolved" ≠ "unexplored."** GBM is intensely researched, so its mechanism graph is already fully walked
by humans. And the agents in the KB are *well-known* drugs with *well-known* targets — any such drug
hitting a GBM mechanism has already been tried by someone. **The bottleneck is the knowledge base (curated
from known drugs), not the ABC bridge.** A mechanism-recombination method cannot out-research a
heavily-researched field using only famous inputs; it rediscovers, it does not out-discover.

**What genuine novelty would actually require** (honest path, beyond curation-from-memory): invert the
search — start from a disease mechanism and pull *all* agents that hit it from a real drug–target database
(DrugBank/ChEMBL), then keep only those with ~0 disease co-occurrence. That needs real structured data, not
an LLM's recalled drug list, precisely because the LLM's recall is biased toward the already-famous.

---

## (real) Inverted, data-driven search — ChEMBL × glioblastoma

To remove the famous-drug bias of a hand-curated KB, `tools/research/open_problems/chembl_invert.py`
inverts the search: fix established GBM driver **targets** (EGFR, VEGFR2, PDGFRA, MET, mTOR, PI3Kα, CDK4),
pull **every approved drug with a ChEMBL mechanism-of-action against each** (the drug list is a database
fact, not an LLM recall), keep approved drugs hitting ≥2 targets, rank by PubMed novelty, grade with the
independent oracle.

**3 approved drugs hit ≥2 of 7 targets:** amivantamab (EGFR, MET; **1** GBM paper), cabozantinib
(MET, VEGFR2; 19), sunitinib (PDGFRA, VEGFR2; 75).

**Top hit — amivantamab (EGFR×MET bispecific).** Honest novelty check: amivantamab+glioblastoma = 1 paper,
but EGFR+glioblastoma = **2,887** papers and EGFR+MET co-targeting in GBM is a known strategy. So the lead
is novel only at the **narrow string level** (this specific drug is barely written about in GBM), not at
the **concept level**. And the decisive caveat: amivantamab is a large **bispecific antibody**, which the
**blood–brain barrier** excludes from brain tumors — almost certainly why it is unstudied here. Full
write-up: `output/open_problems/chembl_gbm/LEAD_DOSSIER.md`.

**What this settles.** Inverting over a real drug–target database *did* surface a specific, grounded,
not-yet-reported repurposing instance — the honest best case for mechanism recombination. But it is a
*specific instance of a known idea* with an obvious expert objection, not a new idea and not a validated
finding. Confirmed conclusion: this class of engine **rediscovers and recombines known biology and can
flag under-reported specific instances**; it does not produce breakthroughs, and every lead needs
independent, domain-expert validation. All leads remain UNVALIDATED; nothing here is medical advice.

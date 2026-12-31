# Discovery experiments

Open-problem discovery runs driven by the **CPU-LLM engine**: using its real
discovery nodes (Frontier → Deepen) to surface novel, citation-grounded hypotheses
from primary literature, verifying novelty independently, filtering by human
judgment, and — where cheap enough — **testing** the hypothesis empirically.

This folder is the home and catalog for that work. Each experiment has its own
subfolder with the deliverables (write-up, figures, posted text) and a README that
links to its code (in `tools/research/open_problems/`) and raw run-data (in
`output/open_problems/`).

## The workflow (every experiment follows this)

1. **Corpus** — fetch ~100 real abstracts (PubMed or arXiv), ingest each as a cited
   source document. No hand-written claims, no full texts.
2. **Frontier** (engine) — parse the prose, extract typed cause→effect edges,
   enumerate and screen combinations, emit ranked `UNVERIFIED_HYPOTHESIS` objects
   with source citations, a falsification test, and a `lead_status`.
3. **Deepen** (engine) — for a `testable` lead, attach the supporting quote to each
   link, list corpus-sourced confounders, and specify a test plan.
4. **Independent novelty check** — a separate oracle (imports **no** engine code)
   measures literature co-occurrence of the combined terms. Zero = unstudied.
5. **Human filter + web verification** — confirm each arm is published while the
   combination is not; reject biologically/physically incoherent leads (e.g. a
   cross-organism pairing with a false-zero co-occurrence).
6. **Test (when feasible)** — run the actual experiment and let the data decide.

> **Machine proposes and grounds; human judges; data decide.** Every engine output
> stays `UNVERIFIED_HYPOTHESIS` and is never self-promoted to fact. Citations are
> real and carried end-to-end — the property a generative LLM cannot guarantee.

## Catalog

| Experiment | Domain | Outcome | Deliverable |
|---|---|---|---|
| [grokking-muon-misalignment](grokking-muon-misalignment/) | AI / training dynamics | **Empirical finding** — Muon ~2× more robust to misalignment than AdamW; confirmed + robustness-tested (30 runs) | PDF + LinkedIn |
| [nfat5-salt-glucose-vsmc-senescence](nfat5-salt-glucose-vsmc-senescence/) | Biomedicine | **Unverified hypothesis** — salt × hyperglycemia may compound on VSMC senescence via NFAT5; novelty survived web check | PDF + LinkedIn |
| [superposition-double-edge](superposition-double-edge/) | AI / interpretability | **Empirical finding (toy)** — feature sparsity jointly drives faster training AND adversarial vulnerability via superposition; the engine bridged two separate literatures, prototype confirmed | PDF + LinkedIn |
| [ai-training-dynamics-scan](ai-training-dynamics-scan/) | AI / training dynamics | **Honest negative + method** — gated per-topic re-runs; coverage gate validated; 4 convergent re-derivations logged as engine-validity wins | README |
| [cpu-llm-independent-evaluation](cpu-llm-independent-evaluation/) | Software evaluation | **Reproduction / boundary (T1)** — frozen 60-case test: strict mode reliable in its documented form; ordinary mode answered 0 of 16 natural questions on real abstracts, and spelling correction can answer a different question | README + data |

### Supporting runs & negative results (raw data in `output/open_problems/`)
These earned their keep by mapping where the engine works and where it does not:

- **50-topic survey** (`output/open_problems/survey50/`) — Frontier + conceptual_frontier
  across 50 non-math open problems in 10 fields. Finding: the engine works where the
  literature is **causal-prose dense** (biomed/biology ~1.5 edges/abstract), weakly in
  physics/materials/chemistry, and fails on math/implementation domains. See
  `survey50/FINDINGS.md`.
- **AI mechanistic probes** (`output/open_problems/frontier_*`) — `in-context learning`
  gave 0 hypotheses (scattered edges), `grokking` gave 15 → the finding above. Lesson:
  anchor on a **tight mechanism**, not a broad label.
- **ECDSA / Bitcoin review** (`ECDSA-ENGINE-REVIEW.md`) — honest post-mortem showing
  the engine produces ~0 hypotheses on sparse-causal-prose crypto/math literature.
- **Biomed controls / noise** (`biomed_controls/`, `biomed_noise/`) — rediscovery-rate
  and false-positive calibration for the novelty oracle.
- **Valuable-leads dossier** (`VALUABLE-LEADS.md`) — the triaged leads with Deepen
  receipts and the rejected cross-organism false-positive.
- **Discovery protocol** (`DISCOVERY-PROTOCOL.md`) — the standardized isolated per-topic
  pipeline with a retrieval coverage gate (run one topic per process).
- **Hypothesis ledger** (`HYPOTHESIS-LEDGER.md`) — all surfaced hypotheses with a
  novelty/testability verdict each, plus the engine-validity scoreboard (convergent
  re-derivations of real published results count as wins, not failures).

## Adding a new experiment

1. `mkdir experiments/<short-slug>/`
2. Put deliverables there (write-up, figures, `linkedin-post.txt` if posted).
3. Add a `README.md` (copy an existing one): one-line summary, result, links to
   code in `tools/research/open_problems/` and data in `output/open_problems/`,
   reproduce steps, and an **honest scope** section.
4. Add a row to the Catalog table above.
5. Keep run-scripts in `tools/research/open_problems/` (their import paths are
   relative to the repo tree) and raw receipts in `output/open_problems/`.

## Standing rules for this work
- Nothing is a "finding" until the main confound is tested. Hypotheses are labeled
  **unverified**; biomedical leads are **not medical advice**.
- No user identity/email is sent to external APIs (generic tool name only).
- "Novelty" = zero literature co-occurrence of the combined terms. It means
  *unstudied*, not *true*.

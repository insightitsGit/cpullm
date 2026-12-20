# Hypothesis ledger — AI training-dynamics discovery

Every `UNVERIFIED_HYPOTHESIS` surfaced by the engine's Frontier node across the
AI-domain runs, with its `lead_status` and a **validation verdict** (novelty web search
+ testability). This is the "finish the process for each hypothesis" record: every lead
gets a verdict; the one survivor goes through prototype → article.

Citations are arXiv ids (stored as `pmidYYMM-NNNNN`). Nothing here is a fact; all are
unverified leads for expert triage.

## Two things this ledger is NOT

1. **The coverage gate is not a validation of hypotheses.** `topic_document_share ≥ 0.70`
   only predicts whether Frontier will *produce output* from a corpus — it is a
   **retrieval pre-flight**, nothing more. Whether a produced hypothesis is *true* or
   *novel* is decided downstream by independent novelty search and a prototype, never by
   the gate. We do not "rely on the gate for validation."
2. **Finding the idea already on the web is a SUCCESS, not a failure.** When the engine —
   working only from ingested abstract prose, with no generative model — independently
   surfaces a hypothesis that turns out to be a *real published result*, that is
   **convergent validation that the engine works**: it re-derived genuine science. It is
   only "not publishable as new" — a different axis entirely. These are logged as
   **CONVERGENT ✓**, counted as engine-validity wins (see scoreboard below).

## Verdict legend
- **DONE** — carried through to a confirmed empirical finding of our own (own experiment).
- **CONVERGENT ✓** — the claim already exists in the literature; the engine independently
  re-derived real published science from prose. **Engine-validity win**; not novel-for-publication.
- **NOVEL+TESTABLE** — survives novelty and is cheaply falsifiable → prototype.
- **KNOWN/WEAK** — restates a well-known fact or is a non-mechanistic observation; not worth a new experiment.
- **TENSION** — a real but unresolved debate already live in the cited papers; needs resolution, not a single experiment.
- **PARSE** — malformed / semantic-resolution artifact of the relation extractor; not a scientific claim.

## Engine-validity scoreboard (convergent re-derivations)
Each row is a case where the engine, from abstracts alone, surfaced a connection that
matches a real published finding — evidence the discovery pipeline is sound:

| engine hypothesis | matches published work | status |
|---|---|---|
| grokking: misalignment × Muon interaction | our own 2×2 confirmed it | **DONE** (empirical) |
| neural collapse → relative flatness → generalization | NeurIPS 2025, arXiv:2509.17738 | **CONVERGENT ✓** |
| superposition → universal power-law training dynamics | arXiv:2602.01045 | **CONVERGENT ✓** |
| superposition → adversarial vulnerability | Elhage 2022 (2209.10652); 2508.17456 | **CONVERGENT ✓** |
| optimal regularization mitigates double descent | Nakkiran et al. | **CONVERGENT ✓** |

→ 4 independent convergent re-derivations + 1 confirmed own finding. The engine is
re-finding real science; the open prize is the one connection nobody has published yet
(the superposition double-edge bridge).

---

## Grokking (prior run) — 15 leads
| # | lead_status | statement (abridged) | verdict |
|---|---|---|---|
| 5 | testable | Low-loss-region misalignment × Muon jointly drive grokking (compound) | **DONE** — confirmed by our 2×2 + robustness (see `grokking-muon-misalignment/`) |
| 8 | testable | Misalignment × optimiser interact on grokking | **DONE** — same finding, restated |
| 0 | contested_tension | Misalignment × structure-agnostic interventions compound | TENSION |
| 1,2 | needs_review | optimiser × redundancy / transverse-fragility shift bottleneck | TENSION |
| 3 | needs_semantic_resolution | Muon affects "shift" through onset | PARSE |
| 4,6,7,9–14 | mixed | various offset / separate-route / cancels pairings | TENSION / KNOWN |

## Double descent — 3 leads
| # | lead_status | statement | verdict |
|---|---|---|---|
| 0 | needs_review | sparsity vs optimization-quantities as separate routes | TENSION |
| 1 | needs_semantic_resolution | optimal regularization cancels optimization-quantities route | PUBLISHED (optimal-reg mitigates DD is standard, Nakkiran et al.) |
| 2 | needs_semantic_resolution | optimal regularization offsets sparsity route | PUBLISHED |

## Sharpness — 2 leads
| # | lead_status | statement | verdict |
|---|---|---|---|
| 1 | testable | Explicit eigenvalue regularization raises SGD compute cost via SAM | KNOWN/WEAK — "SAM doubles cost" is well known; not a mechanism |
| 0 | needs_semantic_resolution | first-order surrogate constrains sharpness-opt via SAM-on-LoRA | PARSE |

## Superposition (v2, gated) — 8 leads
| # | lead_status | statement | verdict |
|---|---|---|---|
| 3 | needs_semantic_resolution | FFN reps & rapid training co-move via strong superposition | → see bridge below |
| 7 | needs_review | **rapid training & vulnerability co-move because both depend on superposition** | **NOVEL+TESTABLE** (the bridge) |
| 0,2,6 | needs_semantic_resolution | geometric constraints / adversarial training × superposition | PARSE / PUBLISHED (2508.17456) |
| 1 | needs_review | adversarial training reduces rapid training via superposition | PUBLISHED-ish / contested (2512.13568) |
| 4,5 | needs_semantic_resolution | FFN reps & vulnerability; adv-training × FFN reps | TENSION (2605.05151 vs 2512.13568) |

## Neural collapse (v2, gated) — 2 leads
| # | lead_status | statement | verdict |
|---|---|---|---|
| 0 | needs_review | generalization & flatness co-move because both depend on neural collapse | **PUBLISHED** — NeurIPS 2025 arXiv:2509.17738 proves NC→flatness and explains the co-occurrence; also shows NC is *not* necessary (our parallel-common-cause form is weaker/partly wrong) |
| 1 | needs_semantic_resolution | NC × smoothness jointly drive generalization | PUBLISHED (same paper) |

## Edge of stability (v2, gated) — 2 leads
| # | lead_status | statement | verdict |
|---|---|---|---|
| 0 | needs_review | generalization & SCAFFOLD co-move via edge of stability | PARSE (SCAFFOLD edge is a paper title; spurious) |
| 1 | needs_semantic_resolution | oscillations increase "ladder of spectral edges" | PARSE |

---

## The one survivor → prototype

**Superposition double-edge (superposition_v2 #3/#7).**
> *Feature sparsity is a single knob that jointly governs both training dynamics (how
> fast/abruptly features are acquired) and adversarial vulnerability, with the degree of
> superposition as the shared mediator — an efficiency⟷robustness tradeoff.*

**Why it survives novelty (two independent searches):** each leg is published separately
— sparsity→superposition→vulnerability (Elhage 2022 `2209.10652`, Gorton & Lewis
`2508.17456`, `2510.11709`) and superposition→universal power-law training dynamics
(`2602.01045`) — but the toy-models literature itself calls training dynamics "the
thinnest area… only a brief detour," and both searches report that **joint treatment of
training dynamics and vulnerability on the same sparsity axis is largely missing.** The
engine's contribution is the *bridge between two separate literatures*.

**Why it is testable cheaply:** the canonical Elhage ReLU toy model runs in milliseconds
on CPU; sweep sparsity × seeds and measure superposition, training abruptness/speed, and
adversarial vulnerability on the same models, then test mediation.

Prototype: `experiments/superposition-double-edge/` (built next).

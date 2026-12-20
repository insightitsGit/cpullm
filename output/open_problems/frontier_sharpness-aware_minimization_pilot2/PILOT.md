# Combined-method pilot — Sharpness-Aware Minimization (SAM)

Pilot of `experiments/COMBINED-DISCOVERY-METHOD.md` on a simulation-provable AI anchor.
Date: 2026-12-20.

## Stage A — corpus
- Source: arXiv, query `abs:"sharpness-aware minimization" AND cat:cs.LG`, 100 abstracts.
- First attempt (anchor "sharpness", broad query) failed the gate at coverage 0.26 —
  polysemous anchor + off-topic retrieval. Tightened per the spec's anchor rule.

## Stage B — coverage gate
- GATE PASS: grade B, `topic_document_share=1.0`, 97 relations, weak-share 0.258.
- Clean, coherent corpus — the retrieval pre-flight is satisfied.

## Stage C — CPU-LLM grounding (Frontier)
- `status=shortage`: 6 leads survived (target min 10); list not padded.
- 11 survivors, 23 scoped edges, 93 relation edges.
- All 6 leads are `pattern:chain` (transitive) or co-variation:
  1. Eigenvalue-Reg → SAM → adversarial robustness
  2. Eigenvalue-Reg → SAM → LM generalization
  3. Eigenvalue-Reg → SAM → generalization (LMs / deep-learning tasks)
  4. robustness & LM-generalization "move together" via SAM
- Grounded, cited base relations (deterministic, from dependency parse):
  - SAM **increases** model generalization — 2010.01412 (orig. SAM), 2110.08529 (LMs), 2410.14802
  - SAM **increases** adversarial robustness — 2305.05392
  - Explicit Eigenvalue Regularization **improves** SAM — 2501.12666
- **Honest read:** on a well-covered SAM corpus the engine surfaces the field
  consensus but no novel sharp interaction. Co-variation/transitive leads only.
  This anchor is "mined out" at the abstract level — a real, informative null for
  stage C, not a failure.

## Stage D — LLM reasoning panel (sharpening)
The grounded relations are all **unconditional** "SAM helps X". The open, falsifiable,
simulation-provable question is the hidden **moderator**: *is SAM's benefit
architecture-invariant?* This directly parallels our validated grokking/Muon result
(an optimizer's effect is conditional on a second factor), and is the named pilot
(optimizer × architecture).

Sharpened prediction (candidate experiment):
> **The test-accuracy benefit of SAM over a matched base optimizer is NOT
> width-invariant: it interacts with model width.** On a fixed task, the SAM gain
> (test-acc_SAM − test-acc_base) changes systematically with hidden width — a
> non-zero optimizer×width interaction term.

- Factorial, cheap, deterministic-seeded: optimizer {base, SAM} × width {small…large},
  ≥5 seeds, measure test-acc gap; report interaction effect size + bootstrap CI (per spec).
- Falsifiable: null = flat SAM gain across width (no interaction).
- Alternative moderator (equally simulable, parallels grokking misalignment knob):
  optimizer {base, SAM} × label-noise {clean, noisy} — does SAM's advantage grow
  under misalignment?

## Stage E — novelty
- SAM→generalization is textbook; the **width-conditionality** of the SAM gain is the
  open part (literature asserts the main effect, rarely maps the moderator surface).
- To confirm at triage before spending simulation compute.

## Stage F — human triage
Owner directive: "start the pilot run" → resolve the named optimizer × architecture
pilot (SAM × width). Label-noise moderator deferred as an optional follow-up.

## Stage G — simulation resolution
Ran `tools/research/open_problems/sam_width/sam_width.py` (optimizer{SGD+mom, SAM} ×
width{16…512} × 5 seeds, paired, small-MNIST). See `output/open_problems/sam_width/`.

## Stage H — honest write-up
`output/open_problems/sam_width/FINDING.md`. Outcome: SAM main effect confirmed
(positive gain at every width, all CIs exclude 0); interaction is a **threshold** —
SAM's benefit is suppressed at the narrowest width (H=16: +0.19 pp) and larger once
there is capacity (H≥32: ~+0.65 pp; narrow-vs-wide contrast +0.46 pp, CI
[+0.36,+0.56]). Monotone trend NOT supported (Spearman CI crosses 0); reported as such.
UNVERIFIED_HYPOTHESIS, scope-limited. Demonstrates the combined method end to end:
CPU-LLM grounds the cited consensus → LLM sharpens the hidden moderator → simulation
resolves it with paired stats and bootstrap CIs.

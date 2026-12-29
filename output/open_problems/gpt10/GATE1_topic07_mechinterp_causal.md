# GPT-10 Topic 7 — Mech-interp causal validation — GATE 1 (prior-art): CORE DECLINE, narrow residue

**Candidate H:** behavioral + internal-activation tests together expose explanations that look
convincing but lack causal validity, on a small net with a known ground-truth circuit.

## Prior-art (date 2026-12-29)
Core claim is already established; this is among the most-worked questions in interpretability.
- arXiv:2605.08012 (Position) "MI Must Disclose Identification Assumptions for Causal Claims" —
  "interpretability illusions": a high validation-metric score mistaken for a causal mechanism
  (traces to Bolukbasi et al. 2021, BERT). Pathway-exclusivity / completeness can fail silently.
- arXiv:2407.08734 (COLM 2024) "Transformer Circuit Faithfulness Metrics are not Robust" —
  small methodological variations shift faithfulness scores a lot; evaluations are intervention-
  sensitive.
- arXiv:2607.08349 (2026) "Certified Interventional Fidelity" — anytime-valid CIs + error
  control for patching effects; explicit sensitivity to intervention distribution; GPT-2 IOI.
- Causal scrubbing (Chan et al.) — a passing hypothesis is explicitly "not guaranteed to be
  faithful"; applied to small transformers. ACDC validated on toy models with known circuit.
- Activation patching can pass "for the wrong reason" (intervention orthogonal to the feature).

## Verdict: CORE CONVERGENT -> decline the core claim.
A demo that behavioral+activation tests expose non-causal explanations re-states the
established "interpretability illusions" literature and the causal-scrubbing caveat.

## Narrow residue (borderline, NOT yet committed)
Both prior-art searches flagged the same unfilled slot: *no study directly measures the
FALSE-POSITIVE RATE of circuit validation on a small model with known ground truth.* Decidable,
CPU-simulatable experiment: train a small net with a KNOWN ground-truth circuit (e.g. modular-
arithmetic / grokking infra we already have), construct deliberately-spurious-but-plausible
"circuits," and measure how often each validator (activation patching, faithfulness-% threshold,
causal scrubbing) wrongly PASSES them; test whether requiring behavioral AND activation
agreement lowers the FPR.
- Ceiling: T2 (methodological diagnostic).
- Risk: HIGH convergent-risk — sits right next to Certified Interventional Fidelity (2607.08349),
  which already does statistical error-control for patching claims. Would need a focused novelty
  check vs CIF specifically (does CIF already report a spurious-circuit FPR?) before committing.

Decision: hold residue; gate Topic 8 next, then decide across topics.

## Competitor head-to-head (CIF 2607.08349 full abstract) -> RESIDUE SURVIVES (T2)
CIF provides a STATISTICAL layer: writes a fidelity/patching metric as a causal estimand and
gives CIs + anytime-valid confidence sequences, including under adaptive sampling; shows when
method differences are not statistically supported. I.e. CIF certifies that a reported number is
STABLE vs sampling/evaluation noise. CIF does NOT construct circuits that are KNOWN to be
causally wrong and measure how often they still pass a standard faithfulness threshold.
=> The controlled FALSE-POSITIVE-RATE benchmark (inject known-spurious-but-plausible circuits
into a toy net with known ground-truth circuit; measure each validator's wrongful pass-rate; test
whether requiring behavioral AND activation agreement lowers FPR) is genuinely unfilled.
- Survives as an honest **T2** methodological diagnostic. Moderate convergent-risk (CIF +
  faithfulness-not-robust are adjacent but answer a different question: stability, not spurious
  acceptance). CPU-simulatable on existing grokking / modular-arithmetic infra.
- **This is the single survivor of GPT-10 Topics {1,7,8}.**

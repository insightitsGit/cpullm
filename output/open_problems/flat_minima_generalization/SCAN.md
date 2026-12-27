# SCAN — Discovery #10: Do flat minima cause generalization?

**Status: UNVERIFIED_HYPOTHESIS.** Minimal model; not a claim about any specific deployed network.

## The open question / contested literature
- **Flatness camp** (Hochreiter–Schmidhuber 1997; Keskar et al. 2017 large-batch sharpness;
  Foret et al. 2021 SAM): flat minima generalize better; sharpness-aware training improves test error.
  Empirically robust and widely used.
- **Dinh et al. 2017, "Sharp Minima Can Generalize For Deep Nets":** for ReLU (positive-homogeneous)
  networks the rescaling symmetry a→αa, b→b/α leaves the function unchanged but can make the Hessian
  arbitrarily sharp. So raw sharpness is **not reparameterization-invariant** and cannot, by itself, be
  the cause of generalization.
- **Current state (incl. 2025 work):** no settled reconciliation. The field drifted to
  *invariant* flatness measures — ASAM (Kwon et al. 2021, scale-invariant adaptive sharpness),
  relative flatness (Petzka et al. 2021), and *balancedness* as SAM's implicit regularizer
  (Li–Zhang–He, ETH 2024; BAR). Classic fact: the per-unit imbalance ‖a‖²−b² is **conserved under
  gradient flow** in homogeneous nets (Du et al. 2018).

## Engine grounding (coverage scaffold)
Consistent with the documented CPU-LLM audit on ML-methodology prose (output/open_problems/
emergent_abilities/CURATED_GROUNDING.md): the Frontier node does not generate typed-relation leads on
results-style ML abstracts. For AI topics the engine is a coverage/terrain scaffold; the lead here comes
from reasoning + simulation. (Web novelty check run instead; see above.)

## The sharp, simulable question
Is the empirical **sharpness → generalization** link carried entirely by a *gauge coordinate* — the
layer **imbalance** of the ReLU rescaling symmetry?

Concretely, on a controlled homogeneous (ReLU) network:
1. Across an ensemble of genuinely-trained models (varied regularization → a spread of real
   generalization gaps), does **raw** sharpness predict the gap?
2. Does the **Dinh rescaling attack** (inject imbalance; function and gap unchanged) destroy the
   raw-sharpness link while a **scale-invariant / balanced** sharpness keeps it?
3. Does raw sharpness's predictiveness decay as a measurable function of **imbalance**, identifying
   imbalance as the gauge coordinate that optimizers keep small?

## Hypothesis
Raw sharpness predicts generalization **only on the balanced submanifold that optimizers occupy**
(weight decay / SGD drive imbalance small). Dinh's counterexample lives *off* that manifold. The
scale-invariant sharpness quotients out the gauge and remains the real predictor; **imbalance measures
how gauge-inflated raw sharpness is**. Both camps are right within their regime.

## Diagnostic
- Raw sharpness S_raw(θ) = E_ε[L(θ+ε) − L(θ)], ε~N(0,σ²I) (the Dinh-vulnerable, SAM-style measure).
- Adaptive sharpness S_adapt(θ) = same with per-parameter perturbation scaled by |θ| (ASAM; scale-invariant).
- Imbalance ρ(θ) = per-unit |‖a_j‖² − b_j²| (gauge coordinate, conserved under gradient flow).
- Prediction: corr(S_raw, gap) high on trained ensemble, → 0 as injected imbalance grows;
  corr(S_adapt, gap) stays high throughout.

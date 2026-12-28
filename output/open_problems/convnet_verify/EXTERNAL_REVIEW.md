# External-LLM review + real-scenario verification (Discoveries #11–#14)

Two extra hardening layers beyond the in-house robustness suites, prompted by the request to "verify with a real
scenario and use GPT for a better harden."

**Status: UNVERIFIED_HYPOTHESIS throughout. Not a claim about any specific deployed model or recording.**

---

## Part A — GPT adversarial review

A real external model (gpt-4o, via the agent proxy; the proxy injects the key, we send a placeholder) was asked to
act as a skeptical peer reviewer of each finding and return structured objections. **Only the scientific content
(claim / method / numbers / caveats) was sent — no author identity, no private details.** Its output is untrusted;
we treat its suggestions as data to verify, and ran the ones that were valid and testable.

gpt-4o's verdict on all four was **"plausible but underpowered,"** and its single most-requested test was the same
each time: **generalize beyond an MLP on MNIST to a convolutional network on a harder dataset** (it also flagged, for
#12, that "the norm might be a proxy for another factor" and that LR auto-picking could bias results; for #14, that
only real neural data would close the loop). The full objections are in `../gpt_review/REVIEW.json`.

That shared critique is exactly the "real scenario" ask, so we ran it.

## Part B — real-scenario verification: a CNN on Fashion-MNIST

A real convolutional network (2 conv + 2 FC, ~0.4M params) on **Fashion-MNIST** (the standard harder drop-in for
MNIST, downloaded from the TensorFlow mirror). Three experiments re-test the surviving AI claims (#11, #12, #13);
#14 is neuroscience and needs real recordings, which we flag rather than fake. See `fig_convnet_verify.png`.

### E1 (#11 BatchNorm) — PARTIAL
BatchNorm trains the CNN **~2× faster** (55 vs 115 steps to threshold) — the core speed benefit replicates on a real
conv net and a harder dataset. But the **max-stable-LR lever did *not* separate** here (both ≈0.2, and the 5-point LR
grid with 2 seeds is too coarse/noisy to resolve it). So the *speed* claim generalizes; the specific *conditioning
mechanism* (higher tolerable LR) is not demonstrated in this setting — consistent with the in-house hardening, which
already found the conditioning story partly architecture-specific.

### E2 (#12 Adam vs SGD) — BOUNDS THE CLAIM
In this regime (small Fashion-MNIST sample, 20% label noise, tuned LRs) **the gap did not appear**: Adam 0.852 ≈ SGD
0.846 (Adam marginally ahead). Adam *did* select a **higher weight norm** (14.8 vs 13.3) — the adaptivity→norm
direction held — but with no generalization gap, there was nothing for the norm to mediate, and adding L2 to Adam
(norm→9.1) slightly *hurt* test accuracy (over-regularized). **Honest conclusion:** the norm-mediation story is real
where a gap exists (the discovery's overparameterized-linear and small-MLP regimes, and the hardening's label-noise
MNIST MLP), but it is **regime-dependent** — a real CNN on Fashion-MNIST in this setting simply does not show the
Adam–SGD gap, so there is nothing to explain. This matches the actual literature, where the gap is strong in some
setups and absent in others. It bounds the claim rather than confirming it here.

### E3 (#13 Lottery Ticket) — CORE CONFIRMED, SUB-CLAIM BOUNDED
At 90% sparsity on the CNN: **mask structure dominates (+0.145** test accuracy vs a random mask — the winning
subnetwork holds while a random mask of equal size collapses). The core claim — "a winning ticket is mostly its mask"
— is the **most robust finding**, surviving the jump to a real conv net + harder data. The **sign** sub-claim does
**not** transfer: same-sign init was *worse* than a fresh reinit (−0.102), and the init residual is **magnitude-led**
(+0.074) — directly reproducing the in-house hardening's CNN result that "init = sign" is MLP-specific. (Seed
variance is high at this sparsity, so the sign sign-flip is noisy; the safe statement is that sign does not help on
the CNN.)

### #14 (Critical brain) — honestly out of scope here
gpt-4o's ask — real neural recordings with known critical/non-critical ground truth — is the right next step, but the
whole point of the discovery is that *ground-truth criticality labels are what the field lacks*. The in-house
hardening already did the strongest surrogate test available (a mimic with identical power-law exponents, which the
scaling-relation + shape battery still caught). Verifying on real recordings needs a curated dataset and is a
separate data-acquisition task, not a CPU simulation.

---

## What the two extra layers changed

| # | In-house hardening said | External review + real CNN/Fashion-MNIST said |
|---|---|---|
| 11 | BN faster; conditioning partly batch-specific | BN **2× faster on a CNN** (✓); max-LR lever unresolved here (bound) |
| 12 | Strong: norm-matching closes the gap | **Gap absent in this real regime** → claim is regime-dependent (bound) |
| 13 | Mask dominates; sign MLP-specific | **Mask dominates on a CNN (+0.145, robust ✓)**; sign confirmed MLP-specific |
| 14 | Mimic with identical marginals caught | Needs real recordings (acknowledged; out of CPU scope) |

**Net:** the external review and the real-scenario test did their job — they **confirmed the single most robust claim
(#13 mask dominance)** on a real convolutional network and harder data, and **honestly bounded** the two that were
setup-sensitive (#11's conditioning lever, #12's gap existence). Nothing was overturned; two claims are now stated
with their regime of validity attached.

Files: `convnet_verify.py`, `convnet_verify_plot.py`, `CONV.json`, `fig_convnet_verify.png`;
`../gpt_review/gpt_review.py`, `../gpt_review/REVIEW.json`.

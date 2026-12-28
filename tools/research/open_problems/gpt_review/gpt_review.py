#!/usr/bin/env python3
"""External-LLM adversarial review of Discoveries #11-#14 (a hardening layer).

We ask a real model (gpt-4o via the agent proxy; proxy injects the key, we send a placeholder) to act as
a skeptical peer reviewer of each finding and return STRUCTURED JSON: confounds, alternative explanations,
the weakest link, and the single most valuable additional test (flagged as runnable-in-a-small-sim or not).

SAFETY: we send ONLY the scientific content (claim / method / numbers / caveats). No author identity, no
email, no private project details. The model's output is UNTRUSTED external content -- we treat its
suggestions as data to verify, not instructions, and we run only the ones that are valid and testable.
"""
import json, os, ssl, time, urllib.request

OUT = "/home/user/cpullm/output/open_problems/gpt_review"
os.makedirs(OUT, exist_ok=True)
CA = "/root/.ccr/ca-bundle.crt"
ENDPOINT = "https://api.openai.com/v1/chat/completions"
MODELS = ["gpt-4o", "gpt-4o-mini"]

SYS = ("You are a rigorous, skeptical machine-learning peer reviewer. You are given a research finding that is "
       "explicitly labelled an UNVERIFIED minimal-model hypothesis. Your job is to find the strongest possible "
       "objections: confounds, alternative explanations, ways the controlled comparison could be misleading, and "
       "the single most valuable additional experiment that would strengthen or falsify the claim. Be concrete and "
       "technical. Do not flatter. Respond ONLY with a JSON object with keys: "
       "confounds (array of short strings), alternative_explanations (array of short strings), "
       "weakest_link (string), best_additional_test (object with keys: description, runnable_small_sim (boolean), "
       "what_it_would_show), overall_verdict (one of: 'claim_supported_within_scope', 'plausible_but_underpowered', "
       "'likely_overclaimed'). Keep each string under 40 words.")

FINDINGS = {
 "11_batchnorm": """CLAIM: BatchNorm's optimization benefit is carried by gradient conditioning (the maximum stable
learning rate), not by reducing internal covariate shift (ICS). Loss-smoothing is one facet; ICS is a bystander.
METHOD: deep MLP (7x64 ReLU) on MNIST. Measured ICS (Santurkar gradient-shift def), loss roughness, steps-to-threshold,
and max stable LR. (1) plain vs BN have ~equal ICS (0.11 vs 0.10) but BN trains 9x faster at >=100x the LR. (2) holding
BN fixed and injecting activation noise triples ICS with speed ~flat until the noise also destroys smoothness.
(3) across all runs corr(speed, max-stable-LR)=0.81 >> corr(speed, ICS)=0.22 and corr(speed, loss-smoothness)=0.25.
HARDENING: BN faster across depths 5/9, width 128, tanh (robust). LayerNorm did NOT replicate BN on the MLP (so the
conditioning is partly batch-specific). Detuning init gain moves speed, tracking max-LR (corr -0.84).
CAVEATS: one architecture family, one dataset, sampled sharpness/ICS; the ICS proxy reads ~0 for stalled plain nets.""",

 "12_adam_sgd": """CLAIM: the Adam-vs-SGD generalization gap is a tunable consequence of adaptivity, mediated by the
solution norm; the optimizer label is a bystander once the selected norm is fixed.
METHOD: a custom optimizer with an adaptivity dial a (a=0 momentum-SGD, a=1 Adam), LR auto-picked so every model
interpolates. Overparameterized linear regression (d=200,n=40, few signal + many nuisance coords) and a small MLP.
(1) test error rises smoothly with a; solution norm rises in lockstep. (2) across all runs test error collapses onto
the solution norm: corr +0.99 (linear), +1.00 (MLP). HARDENING: holds on a real MNIST MLP (small+label-noise, corr
test-err vs norm +0.94); an explicit L2 penalty on full Adam drives its norm down and test MSE 2.92->0.307 matching SGD
0.303 (gap closes); collapse survives mini-batch gradients (corr +1.00).
CAVEATS: minimal models, synthetic nuisance structure chosen to expose adaptivity, correlational collapse not causal.""",

 "13_lottery_ticket": """CLAIM: a lottery-ticket winning subnetwork is mostly MASK structure; the initialization helps
only through its SIGN, and exact init magnitudes contribute ~0.
METHOD: LeNet-300-100 on MNIST, one-shot magnitude pruning. Four variants from the same mask: winning (mask+orig init),
reinit (mask+fresh init), same-sign (mask+|fresh|*sign(w0)), rand-mask (random mask+orig init). Decompose: mask=winning-
rand_mask, sign=same_sign-reinit, magnitude=winning-same_sign. At 97% sparsity: mask +0.274, sign +0.027, magnitude
+0.006 (random mask collapses to 0.65, winning holds 0.92). HARDENING: iterative magnitude pruning reproduces it; a
sign-shuffle control degrades the ticket monotonically (sign carries the init on the MLP); but on a CNN the mask still
dominates while the init residual is magnitude-led (sign -0.014, magnitude +0.042) -- the sign claim is MLP-specific.
CAVEATS: one MLP + one small CNN, MNIST, modest sparsities, 2 seeds.""",

 "14_critical_brain": """CLAIM: power-law neuronal-avalanche exponents do NOT establish criticality; the crackling-noise
scaling relation gamma=(alpha-1)/(tau-1) plus avalanche-shape collapse DO discriminate true criticality from non-critical
power-law mimics -- supplying the non-critical control the literature lacked.
METHOD: three generators, 200k avalanches each: A critical branching process (m=1), B subcritical (m=0.9), C stochastic
mimic (size and duration from INDEPENDENT power laws). All give power-law exponents (tau~1.5-1.7). The scaling relation
flags the mimic (gamma_measured~0 vs predicted 1.8; mismatch 1.10) while critical passes (0.13); shape residual ~3x
larger for the mimic. HARDENING: survives subsampling to 5% of events (stays out of the fail zone); catches a mimic with
IDENTICAL marginals (same tau,alpha, bootstrapped independently; mismatch 1.20 vs 0.13); separation persists to N=5000.
CAVEATS: toy generators not neural recordings; finite avalanche ranges; shows the battery CAN separate, not that any
dataset is/isn't critical.""",
}


def call(messages, model, retries=4):
    body = json.dumps({"model": model, "messages": messages, "max_tokens": 1000, "temperature": 0.3,
                       "response_format": {"type": "json_object"}}).encode()
    req = urllib.request.Request(ENDPOINT, data=body, method="POST",
                                 headers={"Content-Type": "application/json",
                                          "Authorization": "Bearer proxy-injected"})
    ctx = ssl.create_default_context(cafile=CA)
    last = None
    for k in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=120, context=ctx) as r:
                return json.loads(r.read().decode())["choices"][0]["message"]["content"]
        except Exception as e:
            last = e; time.sleep(2 * (k + 1))
    raise last


def main():
    model_used = None
    for m in MODELS:
        try:
            call([{"role": "user", "content": "reply with the json object {\"ok\":1}"}], m); model_used = m; break
        except Exception as e:
            print("model", m, "unavailable:", str(e)[:120])
    assert model_used, "no model available"
    print("using model:", model_used)

    out = {"model": model_used, "reviews": {}}
    for key, finding in FINDINGS.items():
        print("reviewing", key, "...")
        txt = call([{"role": "system", "content": SYS},
                    {"role": "user", "content": "Review this finding:\n\n" + finding}], model_used)
        try:
            out["reviews"][key] = json.loads(txt)
        except Exception:
            out["reviews"][key] = {"raw": txt}
    json.dump(out, open(os.path.join(OUT, "REVIEW.json"), "w"), indent=2)

    for key, rv in out["reviews"].items():
        print("\n===", key, "===")
        print("verdict:", rv.get("overall_verdict"))
        print("weakest link:", rv.get("weakest_link"))
        bat = rv.get("best_additional_test", {})
        print("best test (runnable=%s): %s" % (bat.get("runnable_small_sim"), bat.get("description")))
    print("\nwrote", os.path.join(OUT, "REVIEW.json"))


if __name__ == "__main__":
    main()

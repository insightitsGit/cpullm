#!/usr/bin/env python3
"""Discovery #9 real-LLM test — read a pretrained chat model's in-context-regression fingerprint.

We ask a real model (gpt-4o-mini via the agent proxy; the proxy injects the key, we send a
placeholder) to do IN-CONTEXT LINEAR REGRESSION: a prompt of (x, y) examples with y = w.x + noise,
then query points. We recover the model's IMPLIED weight vector hat_w by least-squares on its
predictions, and build the per-eigendirection recovered-weight ratio m_i = hat_w_i / w_i (Discovery #9
diagnostic). On the SAME data we compute OLS and ridge reference fingerprints, so the model's curve is
interpretable: ~flat-at-1 = OLS-like (recovers every direction); falling for small-lambda directions =
regularized (ridge/GD-like, under-recovers low-variance directions); ~0 = not regressing.

Honest scope: gpt-4o-mini is a chat model, not trained for numeric ICL regression; d is kept small.
We report (a) does it regress at all (corr of its predictions with the truth), and (b) the fingerprint
shape vs the OLS/ridge references. Not a claim about any deployed model.

Env: ICL_DRAWS (default 12), ICL_PILOT=1 for a 2-draw verbose pilot. CA bundle for proxy TLS.
"""
import json, os, re, ssl, time, urllib.request
import numpy as np

OUT = "/home/user/cpullm/output/open_problems/icl_gradient_descent"
os.makedirs(OUT, exist_ok=True)
CA = "/root/.ccr/ca-bundle.crt"
MODEL = os.environ.get("ICL_MODEL", "gpt-4o-mini")
ENDPOINT = "https://api.openai.com/v1/chat/completions"
rng = np.random.default_rng(20261225)

D = 3
LAM = np.array([4.0, 1.0, 0.25])           # anisotropic covariate spectrum (kappa=16)
SIGMA = 0.6                                 # label noise std
N_CTX = 18
N_Q = 24                                    # more queries per draw -> cleaner weight recovery
LAM_R = 1.0                                 # ridge reference strength

def call(messages, max_tokens=800, temperature=0.0, retries=4):
    body = json.dumps({"model": MODEL, "messages": messages,
                       "max_tokens": max_tokens, "temperature": temperature}).encode()
    headers = {"Content-Type": "application/json", "Authorization": "Bearer proxy-injected"}
    req = urllib.request.Request(ENDPOINT, data=body, method="POST", headers=headers)
    ctx = ssl.create_default_context(cafile=CA)
    last = None
    for k in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=90, context=ctx) as r:
                d = json.loads(r.read().decode())
            return d["choices"][0]["message"]["content"]
        except Exception as e:
            last = e; time.sleep(2*(k+1))
    raise RuntimeError(f"API failed: {last}")

def fmt_vec(x): return "[" + ", ".join(f"{v:+.2f}" for v in x) + "]"

def make_prompt(Xc, yc, Xq):
    terms = " + ".join(f"w{j+1}*x{j+1}" for j in range(D))
    lines = [f"You are given labeled examples where the label y is a fixed linear function of the "
             f"input vector x plus small noise: y = {terms} + noise, for hidden constants "
             f"w1..w{D}. Infer the linear rule from the examples and predict y for each query.",
             "", "Examples:"]
    for xi, yi in zip(Xc, yc):
        lines.append(f"x = {fmt_vec(xi)}  ->  y = {yi:+.2f}")
    lines += ["", "Queries (give your best numeric prediction of y for each):"]
    for j, xq in enumerate(Xq):
        lines.append(f"Q{j+1}: x = {fmt_vec(xq)}")
    lines += ["", "Output ONLY one line per query in the exact form 'Q<k>: <number>', nothing else."]
    return "\n".join(lines)

def parse_preds(text, nq):
    preds = {}
    for m in re.finditer(r"Q\s*(\d+)\s*[:=]\s*(-?\d+(?:\.\d+)?)", text):
        preds[int(m.group(1))] = float(m.group(2))
    return [preds.get(j+1, np.nan) for j in range(nq)]

def recover_w(Xq, yhat):
    """least-squares weight vector implied by (query -> prediction)."""
    good = ~np.isnan(yhat)
    if good.sum() < D+1: return np.full(D, np.nan), int(good.sum())
    w, *_ = np.linalg.lstsq(Xq[good], np.array(yhat)[good], rcond=None)
    return w, int(good.sum())

def ols_pred(Xc, yc, Xq):
    w,*_ = np.linalg.lstsq(Xc, yc, rcond=None); return Xq@w, w
def ridge_pred(Xc, yc, Xq, lr=LAM_R):
    n,d = Xc.shape; w = np.linalg.solve(Xc.T@Xc/n + lr*np.eye(d), Xc.T@yc/n); return Xq@w, w

def main():
    pilot = os.environ.get("ICL_PILOT") == "1"
    R = 2 if pilot else int(os.environ.get("ICL_DRAWS", "12"))
    L = np.sqrt(LAM)
    llm_ratios, ols_ratios, rid_ratios = [], [], []
    all_true, all_pred = [], []
    rows = []
    for r in range(R):
        w = rng.choice([-1.0, 1.0], size=D)
        Xc = rng.standard_normal((N_CTX, D)) * L
        yc = Xc @ w + SIGMA * rng.standard_normal(N_CTX)
        Xq = rng.standard_normal((N_Q, D)) * L
        y_true = Xq @ w
        text = call([{"role": "user", "content": make_prompt(Xc, np.round(yc,2), Xq)}])
        yhat = parse_preds(text, N_Q)
        wq, ngood = recover_w(Xq, yhat)
        # reference fingerprints from the model's recovery pipeline on identical data
        _, w_ols = ols_pred(Xc, yc, Xq)
        _, w_rid = ridge_pred(Xc, yc, Xq)
        if not np.any(np.isnan(wq)):
            llm_ratios.append(wq * w)          # m_i = hat_w_i/w_i ; w=+-1 so = hat_w_i*w_i
        ols_ratios.append(w_ols * w); rid_ratios.append(w_rid * w)
        good = ~np.isnan(np.array(yhat))
        all_true += list(y_true[good]); all_pred += list(np.array(yhat)[good])
        rows.append({"draw": r, "w": w.tolist(), "n_parsed": ngood,
                     "hat_w": (wq.tolist() if not np.any(np.isnan(wq)) else None)})
        if pilot:
            print(f"draw {r}: parsed {ngood}/{N_Q}; w={w.tolist()}")
            print(f"  raw reply head: {text[:160]!r}")
            print(f"  recovered hat_w = {np.round(wq,2).tolist()}  (true w={w.tolist()})")

    corr = float(np.corrcoef(all_true, all_pred)[0,1]) if len(all_true) > 3 else float("nan")
    def finger(ratios):
        a = np.array(ratios); return a.mean(0).tolist(), (a.std(0)/np.sqrt(len(a))).tolist()
    llm_m, llm_se = finger(llm_ratios) if llm_ratios else ([float("nan")]*D,[0]*D)
    ols_m, _ = finger(ols_ratios); rid_m, _ = finger(rid_ratios)
    out = {"model": MODEL, "d": D, "lambda": LAM.tolist(), "sigma": SIGMA, "draws": R,
           "n_ctx": N_CTX, "n_q": N_Q, "lam_r": LAM_R,
           "regression_corr": corr, "n_valid_draws": len(llm_ratios),
           "fingerprint": {"llm_mean": llm_m, "llm_se": llm_se, "ols_mean": ols_m, "ridge_mean": rid_m},
           "dist_to_ols": float(np.linalg.norm(np.array(llm_m)-np.array(ols_m))),
           "dist_to_ridge": float(np.linalg.norm(np.array(llm_m)-np.array(rid_m))),
           "scatter": {"true": [float(v) for v in all_true], "pred": [float(v) for v in all_pred]},
           "rows": rows}
    tag = "_pilot" if pilot else ""
    json.dump(out, open(os.path.join(OUT, f"ICL_LLM{tag}.json"), "w"), indent=2, default=float)
    print(f"\nmodel={MODEL} draws={R} valid={len(llm_ratios)}")
    print(f"regression correlation (pred vs truth): {corr:.3f}  "
          f"({'regresses' if corr>0.3 else 'weak/none'})")
    print("fingerprint m_i = recovered/true, by eigenvalue (large -> small):")
    print(" lambda :", [f'{x:5.2f}' for x in LAM])
    print(" LLM    :", [f'{x:5.2f}' for x in llm_m])
    print(" OLS ref:", [f'{x:5.2f}' for x in ols_m])
    print(" ridge  :", [f'{x:5.2f}' for x in rid_m])
    print("wrote", os.path.join(OUT, f"ICL_LLM{tag}.json"))

if __name__ == "__main__":
    main()

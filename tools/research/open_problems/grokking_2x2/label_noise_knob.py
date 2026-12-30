"""#38 (P1.3): a SECOND misalignment knob for the grokking optimizer x misalignment interaction.

The headline 2x2 used train-data FRACTION as the misalignment proxy. A reviewer asked whether the
interaction is about misalignment itself or just that one proxy. Here we hold fraction FIXED (0.5) and
vary a different knob: LABEL NOISE on the training set (a fraction eps of train labels corrupted to a
random wrong class). Noisy train labels misalign the train low-loss region from the clean validation
region, independently of data fraction.

Per-optimizer tuned configs (as in the headline 2x2): AdamW lr 1e-3 / wd 2.0; Muon lr 2e-2 / wd 0.5.
Response: grok_step (first step with CLEAN-test acc >= 0.9). For each optimizer, the misalignment
slowdown R = grok(noisy) / grok(clean). Prediction (if the interaction generalizes beyond the fraction
proxy): R_AdamW > R_Muon, same direction as the fraction result. Bootstrap log10(R) CIs per optimizer;
non-overlap => clean. Resumable (one JSON per cell). CPU-only, UNVERIFIED_HYPOTHESIS.
"""
from __future__ import annotations
import json, sys, time
from pathlib import Path
import numpy as np
import torch
import torch.nn.functional as F

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import grok_run as gr   # reuse MLP, Muon, acc, run config

OUT = Path("/home/user/cpullm/output/open_problems/grokking_2x2/label_noise")
OUT.mkdir(parents=True, exist_ok=True)

P = 71
FRAC = 0.5
NOISE = [0.0, 0.05, 0.10]       # eps: clean, mild, stronger misalignment
SEEDS = [0, 1, 2]
STEPS = 20000
WD = {"adamw": 2.0, "muon": 0.5}


def make_data_noisy(p, frac, seed, eps):
    """Same split as gr.make_data, then corrupt a fraction eps of TRAIN labels to a random wrong class.
    Test labels stay clean (grokking = generalization to the true function)."""
    xtr, ytr, xte, yte = gr.make_data(p, frac, seed)
    if eps > 0:
        g = torch.Generator().manual_seed(seed * 7 + 123)
        ntr = len(ytr)
        k = int(round(eps * ntr))
        idx = torch.randperm(ntr, generator=g)[:k]
        offset = torch.randint(1, p, (k,), generator=g)      # 1..p-1 => guaranteed different class
        ytr = ytr.clone()
        ytr[idx] = (ytr[idx] + offset) % p
    return xtr, ytr, xte, yte


def run_cell(opt_name, eps, seed):
    """Mirror gr.run but with label noise injected; grok measured on CLEAN test set."""
    torch.manual_seed(seed)
    xtr, ytr, xte, yte = make_data_noisy(P, FRAC, seed, eps)
    model = gr.MLP(P, 128, 256)
    wd = WD[opt_name]
    if opt_name == "adamw":
        opt = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=wd, betas=(0.9, 0.98))
        muon = None
    else:
        muon_p = [model.fc1.weight, model.fc2.weight]; adam_p = [model.emb.weight]
        muon = gr.Muon(muon_p, lr=2e-2, momentum=0.95, weight_decay=wd)
        opt = torch.optim.AdamW(adam_p, lr=1e-3, weight_decay=wd, betas=(0.9, 0.98))
    grok_step = mem_step = None
    t0 = time.time()
    for s in range(STEPS + 1):
        model.train(); opt.zero_grad()
        if muon: muon.zero_grad()
        F.cross_entropy(model(xtr), ytr).backward()
        opt.step()
        if muon: muon.step()
        if s % 50 == 0:
            tra = gr.acc(model, xtr, ytr); tea = gr.acc(model, xte, yte)
            if mem_step is None and tra >= 0.99: mem_step = s
            if grok_step is None and tea >= 0.90: grok_step = s
            if grok_step is not None and s >= grok_step + 300: break
    return dict(opt=opt_name, eps=eps, seed=seed, p=P, frac=FRAC, wd=wd, steps_run=s,
                grok_step=grok_step, mem_step=mem_step,
                final_test_acc=gr.acc(model, xte, yte), wall_s=round(time.time() - t0, 1))


def tag(o, e, s): return f"{o}_eps{e}_s{s}"


def main():
    t0 = time.time()
    results = []
    for opt in ("adamw", "muon"):
        for eps in NOISE:
            for seed in SEEDS:
                f = OUT / f"{tag(opt, eps, seed)}.json"
                if f.exists():
                    results.append(json.loads(f.read_text())); continue
                r = run_cell(opt, eps, seed)
                f.write_text(json.dumps(r))
                results.append(r)
                print(f"  {tag(opt,eps,seed)}: grok={r['grok_step']} "
                      f"test={r['final_test_acc']:.2f} ({time.time()-t0:.0f}s)", flush=True)

    # ---- analysis: per-optimizer misalignment slowdown R = grok(noisy)/grok(clean), bootstrap log10 R
    def cell(o, e): return [r["grok_step"] for r in results if r["opt"] == o and r["eps"] == e]
    summary = {"meta": dict(P=P, FRAC=FRAC, NOISE=NOISE, SEEDS=SEEDS, STEPS=STEPS, wd=WD,
                            knob="train label noise (fraction corrupted)"),
               "cell_means": {}, "slowdown_R": {}}
    rng = np.random.default_rng(0)
    for o in ("adamw", "muon"):
        clean = cell(o, 0.0)
        summary["cell_means"][o] = {str(e): (None if None in cell(o, e)
                                             else float(np.mean(cell(o, e)))) for e in NOISE}
        strongest = NOISE[-1]
        noisy = cell(o, strongest)
        if None in clean or None in noisy:
            summary["slowdown_R"][o] = {"R": None, "note": "censored (a cell never grokked)",
                                        "clean": clean, "noisy": noisy}
            continue
        # per-seed R (seeds paired), bootstrap over seeds
        clean = np.array(clean, float); noisy = np.array(noisy, float)
        Rseed = noisy / clean
        boot = [np.log10(Rseed[rng.integers(0, len(Rseed), len(Rseed))]).mean() for _ in range(5000)]
        summary["slowdown_R"][o] = dict(
            eps=strongest, clean_mean=float(clean.mean()), noisy_mean=float(noisy.mean()),
            R=float(Rseed.mean()), log10R=float(np.log10(Rseed).mean()),
            log10R_ci95=[float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))])
    # verdict
    ra, rm = summary["slowdown_R"]["adamw"], summary["slowdown_R"]["muon"]
    if ra.get("R") and rm.get("R"):
        ci_a, ci_m = ra["log10R_ci95"], rm["log10R_ci95"]
        nonoverlap = ci_a[0] > ci_m[1] or ci_m[0] > ci_a[1]
        summary["verdict"] = dict(
            R_adamw=round(ra["R"], 2), R_muon=round(rm["R"], 2),
            adamw_more_sensitive=ra["R"] > rm["R"], ci_nonoverlap=bool(nonoverlap),
            interpretation=("CONFIRMS on a 2nd knob: AdamW more misalignment-sensitive than Muon via "
                            "label noise too (direction matches the data-fraction result)"
                            if ra["R"] > rm["R"] and nonoverlap else
                            "DIRECTION matches but CIs overlap (weaker)" if ra["R"] > rm["R"] else
                            "DOES NOT confirm: the 2nd knob does not reproduce the AdamW>Muon ordering"))
    else:
        summary["verdict"] = {"interpretation": "censored; see slowdown_R notes"}
    summary["runtime_s"] = round(time.time() - t0, 1)
    (OUT / "LABEL_NOISE.json").write_text(json.dumps({"runs": results, "summary": summary}, indent=1))
    print("\n=== LABEL-NOISE KNOB (eps=%.2f vs clean, frac=%.1f) ===" % (NOISE[-1], FRAC), flush=True)
    print(json.dumps(summary["slowdown_R"], indent=1), flush=True)
    print("VERDICT:", json.dumps(summary["verdict"], indent=1), flush=True)


if __name__ == "__main__":
    main()

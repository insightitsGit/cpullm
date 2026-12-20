"""Revision run for the Muon x misalignment grokking study (reviewer items P1.1/P1.2/P1.5).

- P1.1 measurement floor: evaluate every EVAL_EVERY=10 steps (not 50) so grok_step is not
  quantized; report raw per-seed grok steps.
- P1.5 more seeds: 6 seeds; effect reported as a slowdown on log10(steps) with a bootstrap CI.
- P1.2 mechanism: log the 2D weight norm (fc1,fc2 Frobenius) and embedding norm along
  training, so we can test whether Muon's smaller slowdown under misalignment tracks
  suppressed weight-norm growth (a standing explanation for grokking delay).

2x2: optimizer {adamw, muon} x train-fraction {0.3 (misaligned), 0.5}. Uses the ORIGINAL
per-optimizer tuned configs (AdamW lr1e-3/wd2.0, Muon lr3e-2/wd0.5, steps 45000); only the
measurement is improved (eval every 10, 6 seeds, weight-norm trajectory). We do NOT change
the hyperparameters -- the earlier matched-wd=1.0 attempt confounded the comparison.
CPU-only, deterministic per seed.
"""
from __future__ import annotations
import json, math, time
from pathlib import Path
import numpy as np
import torch, torch.nn.functional as F

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from grok_run import MLP, Muon, make_data, acc  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "grokking_2x2"
torch.set_num_threads(4)

# Original 2x2 per-optimizer tuned configs (sweep.py): the main effect is deliberately
# confounded; the INTERACTION is the claim. We keep these exact configs and only improve
# the measurement (eval every 10, 6 seeds, weight-norm trajectory logged).
OPT_CFG = {"adamw": dict(lr=1e-3, wd=2.0), "muon": dict(lr=3e-2, wd=0.5)}
FRACS = [0.3, 0.5]
SEEDS = [0, 1, 2, 3, 4, 5]
EVAL_EVERY = 10
MAX_STEPS = 45000


def weight_norm_2d(model):
    return float((model.fc1.weight.detach().norm() ** 2 + model.fc2.weight.detach().norm() ** 2).sqrt())


def run_logged(opt_name, frac, seed):
    torch.manual_seed(seed)
    xtr, ytr, xte, yte = make_data(71, frac, seed)
    model = MLP(71, 128, 256)
    cfg = OPT_CFG[opt_name]
    wd, lr = cfg["wd"], cfg["lr"]
    if opt_name == "adamw":
        opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=wd, betas=(0.9, 0.98))
        muon = None
    else:
        muon = Muon([model.fc1.weight, model.fc2.weight], lr=lr, momentum=0.95, weight_decay=wd)
        opt = torch.optim.AdamW([model.emb.weight], lr=1e-3, weight_decay=wd, betas=(0.9, 0.98))

    grok_step = mem_step = None
    norm_at_mem = norm_at_grok = peak_norm = None
    traj = []
    for s in range(MAX_STEPS + 1):
        opt.zero_grad()
        if muon:
            muon.zero_grad()
        loss = F.cross_entropy(model(xtr), ytr)
        loss.backward()
        opt.step()
        if muon:
            muon.step()
        if s % EVAL_EVERY == 0:
            tra, tea = acc(model, xtr, ytr), acc(model, xte, yte)
            wn = weight_norm_2d(model)
            peak_norm = wn if peak_norm is None else max(peak_norm, wn)
            traj.append((s, tra, tea, wn))
            if mem_step is None and tra >= 0.99:
                mem_step, norm_at_mem = s, wn
            if grok_step is None and tea >= 0.90:
                grok_step, norm_at_grok = s, wn
            if grok_step is not None and s >= grok_step + 300:
                break
    return dict(opt=opt_name, frac=frac, seed=seed, grok_step=grok_step, mem_step=mem_step,
                norm_at_mem=norm_at_mem, norm_at_grok=norm_at_grok, peak_norm=peak_norm,
                final_test_acc=traj[-1][2], norm_traj=[(s, round(w, 3)) for s, _, _, w in traj[::5]])


def boot_ci(vals, f, n=5000, seed=0):
    rng = np.random.default_rng(seed)
    vals = np.asarray(vals, float)
    stats = [f(rng.choice(vals, len(vals), replace=True)) for _ in range(n)]
    return float(np.percentile(stats, 2.5)), float(np.percentile(stats, 97.5))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    runs, t0 = [], time.time()
    for opt_name in ["adamw", "muon"]:
        for frac in FRACS:
            for sd in SEEDS:
                r = run_logged(opt_name, frac, sd)
                runs.append(r)
                print(f"{opt_name:<5} frac={frac} seed={sd} grok={r['grok_step']} mem={r['mem_step']} "
                      f"peak_norm={r['peak_norm']:.1f} norm@grok={r['norm_at_grok']}", flush=True)
                (OUT / "REVISION.json").write_text(json.dumps(
                    dict(meta=dict(opt_cfg=OPT_CFG, fracs=FRACS, seeds=SEEDS, eval_every=EVAL_EVERY,
                                   seconds=round(time.time() - t0, 1), completed=len(runs)),
                         runs=runs), indent=1))

    # analysis: slowdown on log10(steps) per optimizer, with bootstrap CI
    def cell(opt_name, frac):
        return [r["grok_step"] for r in runs if r["opt"] == opt_name and r["frac"] == frac and r["grok_step"]]
    summary = {}
    for opt_name in ["adamw", "muon"]:
        lo, hi = cell(opt_name, 0.5), cell(opt_name, 0.3)
        log_slow = math.log10(np.mean(hi)) - math.log10(np.mean(lo))
        ratio = np.mean(hi) / np.mean(lo)
        summary[opt_name] = dict(
            grok_low_frac=[int(np.mean(hi)), int(np.std(hi))], grok_high_frac=[int(np.mean(lo)), int(np.std(lo))],
            raw_low=hi, raw_high=lo, slowdown_ratio=round(float(ratio), 2),
            log10_slowdown=round(float(log_slow), 3))
    # interaction: difference of log-slowdowns (AdamW - Muon) with bootstrap CI over seeds
    a_hi, a_lo = cell("adamw", 0.3), cell("adamw", 0.5)
    m_hi, m_lo = cell("muon", 0.3), cell("muon", 0.5)
    inter = (math.log10(np.mean(a_hi)) - math.log10(np.mean(a_lo))) - \
            (math.log10(np.mean(m_hi)) - math.log10(np.mean(m_lo)))

    def inter_stat(idx):
        return (math.log10(np.mean([a_hi[i] for i in idx])) - math.log10(np.mean([a_lo[i] for i in idx]))) - \
               (math.log10(np.mean([m_hi[i] for i in idx])) - math.log10(np.mean([m_lo[i] for i in idx])))
    rng = np.random.default_rng(0)
    n = min(len(a_hi), len(a_lo), len(m_hi), len(m_lo))
    boots = [inter_stat(rng.integers(0, n, n)) for _ in range(5000)]
    summary["interaction_log10"] = dict(value=round(float(inter), 3),
                                        ci95=[round(float(np.percentile(boots, 2.5)), 3),
                                              round(float(np.percentile(boots, 97.5)), 3)])
    # mechanism: peak weight norm per cell
    for opt_name in ["adamw", "muon"]:
        for frac in FRACS:
            ns = [r["peak_norm"] for r in runs if r["opt"] == opt_name and r["frac"] == frac]
            summary[f"peaknorm_{opt_name}_{frac}"] = [round(float(np.mean(ns)), 2), round(float(np.std(ns)), 2)]
    (OUT / "REVISION_SUMMARY.json").write_text(json.dumps(summary, indent=1))
    print("\n== slowdown (grok steps, low-frac/high-frac) ==")
    for o in ["adamw", "muon"]:
        print(f"  {o}: {summary[o]['slowdown_ratio']}x  log10={summary[o]['log10_slowdown']}  "
              f"raw_low(0.3)={summary[o]['raw_low']}  raw_high(0.5)={summary[o]['raw_high']}")
    print(f"  interaction (log10, AdamW-Muon) = {summary['interaction_log10']['value']} "
          f"CI95 {summary['interaction_log10']['ci95']}")
    print(f"\nwrote {OUT/'REVISION.json'} and {OUT/'REVISION_SUMMARY.json'}")


if __name__ == "__main__":
    main()

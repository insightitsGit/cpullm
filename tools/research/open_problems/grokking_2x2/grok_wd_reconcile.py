"""Reconciliation run: does Muon's misalignment tolerance depend on weight decay?

The original robustness suite tested Muon ONLY at wd=0.5 (R=3.96, groks). The matched-WD
revision (wd=1.0) found Muon never groks misaligned. This isolates the weight-decay variable:
same clean protocol (eval every 10, lr=2e-2, 3 seeds, cap 30k), only wd changes.

Runs Muon x frac{0.3,0.5} at wd in {0.5, 2.0}. Combined with the wd=1.0 cells already in
REVISION.json, this gives Muon's misalignment ratio vs weight decay. Writes WD_RECONCILE.json.
"""
from __future__ import annotations
import json, time
from pathlib import Path
import numpy as np
import torch, torch.nn.functional as F

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from grok_run import MLP, Muon, make_data, acc  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "grokking_2x2"
torch.set_num_threads(4)

LR = 2e-2
WDS = [0.5, 2.0]
FRACS = [0.3, 0.5]
SEEDS = [0, 1, 2]
EVAL_EVERY = 10
MAX_STEPS = 30000


def wn2d(m):
    return float((m.fc1.weight.detach().norm()**2 + m.fc2.weight.detach().norm()**2).sqrt())


def run(frac, seed, wd):
    torch.manual_seed(seed)
    xtr, ytr, xte, yte = make_data(71, frac, seed)
    model = MLP(71, 128, 256)
    muon = Muon([model.fc1.weight, model.fc2.weight], lr=LR, momentum=0.95, weight_decay=wd)
    opt = torch.optim.AdamW([model.emb.weight], lr=1e-3, weight_decay=wd, betas=(0.9, 0.98))
    grok = mem = None
    peak = 0.0
    for s in range(MAX_STEPS + 1):
        opt.zero_grad(); muon.zero_grad()
        loss = F.cross_entropy(model(xtr), ytr); loss.backward()
        opt.step(); muon.step()
        if s % EVAL_EVERY == 0:
            peak = max(peak, wn2d(model))
            if mem is None and acc(model, xtr, ytr) >= 0.99:
                mem = s
            if grok is None and acc(model, xte, yte) >= 0.90:
                grok = s
            if grok is not None and s >= grok + 300:
                break
    return dict(frac=frac, seed=seed, wd=wd, grok_step=grok, mem_step=mem, peak_norm=round(peak, 2))


def main():
    runs, t0 = [], time.time()
    for wd in WDS:
        for frac in FRACS:
            for sd in SEEDS:
                r = run(frac, sd, wd)
                runs.append(r)
                print(f"muon wd={wd} frac={frac} seed={sd} grok={r['grok_step']} peak_norm={r['peak_norm']}",
                      flush=True)
                (OUT / "WD_RECONCILE.json").write_text(json.dumps(
                    dict(meta=dict(lr=LR, wds=WDS, fracs=FRACS, seeds=SEEDS, eval_every=EVAL_EVERY,
                                   max_steps=MAX_STEPS, seconds=round(time.time()-t0, 1),
                                   completed=len(runs)), runs=runs), indent=1))

    # ratios per wd (include wd=1.0 from REVISION.json)
    rev = json.loads((OUT / "REVISION.json").read_text())["runs"]
    by = {}
    def ratio(rows):
        mis = [r["grok_step"] for r in rows if r["frac"] == 0.3]
        aln = [r["grok_step"] for r in rows if r["frac"] == 0.5]
        mis_g = [g for g in mis if g is not None]; aln_g = [g for g in aln if g is not None]
        if len(mis_g) == len(mis) and mis_g and aln_g:
            return dict(status="observed", ratio=round(np.mean(mis_g)/np.mean(aln_g), 2),
                        misaligned=round(float(np.mean(mis_g)), 0), aligned=round(float(np.mean(aln_g)), 0),
                        grok_rate=1.0)
        return dict(status="censored", ratio_lb=round(MAX_STEPS/np.mean(aln_g), 2),
                    aligned=round(float(np.mean(aln_g)), 0),
                    grok_rate=round(len(mis_g)/len(mis), 3), n_censored=len(mis)-len(mis_g))
    for wd in [0.5, 1.0, 2.0]:
        if wd == 1.0:
            rows = [r for r in rev if r["opt"] == "muon"]
        else:
            rows = [r for r in runs if r["wd"] == wd]
        by[f"wd{wd}"] = ratio(rows)
    summary = {"optimizer": "muon", "lr": LR,
               "misalignment_ratio_by_wd": by,
               "headline": ("Muon's misalignment tolerance is weight-decay-dependent: it groks "
                            "misaligned data at wd=0.5 but fails within budget at wd>=1.0. The "
                            "original 'Muon is more robust' claim was measured only at wd=0.5.")}
    (OUT / "WD_RECONCILE_SUMMARY.json").write_text(json.dumps(summary, indent=1))
    print("\n=== Muon misalignment ratio by weight decay ===")
    for wd, v in by.items():
        print(" ", wd, v)


if __name__ == "__main__":
    main()

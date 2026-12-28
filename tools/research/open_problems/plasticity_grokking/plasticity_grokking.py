#!/usr/bin/env python3
"""Does plasticity loss GATE grokking -- and is the lever effective-LR or effective-RANK?

A live tension between two 2025 accounts:
  - Lyle et al. (CoLLAs 2025): grokking & plasticity share feature-learning dynamics; the lever is the
    EFFECTIVE LEARNING RATE (ELR re-warming induces grokking / restores plasticity).
  - Spectral-collapse camp (Prakash et al. 2025): plasticity loss is driven by effective-RANK / curvature
    collapse; the fix is rank/curvature restoration.

Nobody has run the discriminating experiment IN THE GROKKING SETTING. We do:
  1. FRESH     : fresh net groks modular addition (confirm), tracking grok-step, effective rank, ELR proxy.
  2. DEPLETED  : pre-train the net on K random-label rounds to induce plasticity loss, THEN the grok task.
                 Does it still grok? delayed? abolished?
  If DEPLETED shows a grok deficit, the discriminator:
  3. DEPLETED+ELR  : Lyle's lever -- periodically re-warm the (nominal) learning rate, weights untouched.
  4. DEPLETED+RANK : spectral lever -- periodically reset dormant units to restore effective rank, LR fixed.
  Whichever restores grokking identifies the causal mechanism.

Reuses the validated grokking code (MLP, make_data, acc). CPU-only, deterministic per seed.
"""
from __future__ import annotations
import argparse, json, sys, time
from pathlib import Path
import torch, torch.nn as nn, torch.nn.functional as F

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "grokking_2x2"))
from grok_run import MLP, make_data, acc  # noqa: E402

OUT = Path("/home/user/cpullm/output/open_problems/plasticity_grokking")


# ---------- metrics ----------
def hidden(model, ab):
    with torch.no_grad():
        e = model.emb(ab); x = e.reshape(e.size(0), -1)
        return F.relu(model.fc1(x))               # (N,h)


def effective_rank(model, probe_ab):
    """Participation-ratio effective rank of the hidden representation: (Σλ)^2/Σλ^2, λ=singular^2."""
    H = hidden(model, probe_ab)
    H = H - H.mean(0, keepdim=True)
    s = torch.linalg.svdvals(H)
    lam = (s ** 2)
    if lam.sum() <= 0:
        return 0.0
    return float((lam.sum() ** 2) / (lam ** 2).sum())


def dormant_fraction(model, probe_ab, tau=0.025):
    """Fraction of hidden units whose mean |activation| is below tau * (layer mean) -- ReDo criterion."""
    H = hidden(model, probe_ab).abs().mean(0)      # (h,)
    score = H / (H.mean() + 1e-9)
    return float((score < tau).float().mean()), (score < tau)


def weight_norm(model):
    return float(torch.sqrt(sum((p ** 2).sum() for p in [model.fc1.weight, model.fc2.weight])))


# ---------- interventions ----------
@torch.no_grad()
def reset_dormant(model, probe_ab, tau=0.025, seed=0):
    """Rank lever: reinitialize the incoming+outgoing weights of dormant hidden units (ReDo)."""
    frac, mask = dormant_fraction(model, probe_ab, tau)
    idx = torch.nonzero(mask).flatten()
    if idx.numel() == 0:
        return 0
    g = torch.Generator().manual_seed(seed)
    for i in idx.tolist():
        nn.init.kaiming_uniform_(model.fc1.weight[i:i+1, :], a=5 ** 0.5, generator=g)
        model.fc2.weight[:, i] = 0.0               # outgoing reset to 0 (ReDo)
    return int(idx.numel())


# ---------- training ----------
def train_task(model, xtr, ytr, xte, yte, probe, opt_fn, steps, lr0, wd,
               track=False, interv=None, rewarm_every=800, rewarm_lr=None, reset_every=800,
               reset_tau=0.025, log_every=100, grok_thresh=0.90, seed=0, early_stop_after=600):
    opt = opt_fn(model, lr0, wd)
    traj, grok_step, mem_step = [], None, None
    for s in range(steps + 1):
        # interventions
        if interv == "elr" and s > 0 and s % rewarm_every == 0:
            for gp in opt.param_groups:
                gp["lr"] = rewarm_lr or (lr0 * 5)   # re-warm nominal LR (decays back below)
        if interv == "elr":
            # linear decay of the (possibly re-warmed) lr back toward lr0 over the window
            for gp in opt.param_groups:
                gp["lr"] = max(lr0, gp["lr"] * 0.997)
        if interv == "rank" and s > 0 and s % reset_every == 0:
            reset_dormant(model, probe, reset_tau, seed=seed + s)

        model.train(); opt.zero_grad()
        loss = F.cross_entropy(model(xtr), ytr); loss.backward(); opt.step()

        if s % log_every == 0:
            tra, tea = acc(model, xtr, ytr), acc(model, xte, yte)
            rec = dict(step=s, train_acc=tra, test_acc=tea, train_loss=loss.item())
            if track:
                df, _ = dormant_fraction(model, probe, reset_tau)
                rec.update(erank=effective_rank(model, probe), wnorm=weight_norm(model), dormant=df)
            traj.append(rec)
            if mem_step is None and tra >= 0.99: mem_step = s
            if grok_step is None and tea >= grok_thresh: grok_step = s
            if grok_step is not None and s >= grok_step + early_stop_after: break
    return dict(grok_step=grok_step, mem_step=mem_step,
                final_test_acc=traj[-1]["test_acc"], final_train_acc=traj[-1]["train_acc"],
                trajectory=traj)


def adamw_fn(model, lr, wd):
    return torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=wd, betas=(0.9, 0.98))


def deplete(model, p, rounds, seed, steps_per=1200, lr=1e-3, wd=0.0):
    """Induce plasticity loss: fit `rounds` successive RANDOM labelings of the full input grid."""
    a = torch.arange(p).repeat_interleave(p); b = torch.arange(p).repeat(p)
    ab = torch.stack([a, b], 1)
    for r in range(rounds):
        g = torch.Generator().manual_seed(seed * 100 + r)
        y = torch.randint(0, p, (p * p,), generator=g)          # random labels
        opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=wd, betas=(0.9, 0.98))
        for _ in range(steps_per):
            opt.zero_grad(); F.cross_entropy(model(ab), y).backward(); opt.step()
    return model


def run_condition(cond, seed, cfg):
    torch.manual_seed(seed)
    p, frac, wd, steps, lr = cfg["p"], cfg["frac"], cfg["wd"], cfg["steps"], cfg["lr"]
    xtr, ytr, xte, yte = make_data(p, frac, seed)
    probe = torch.stack([torch.arange(p).repeat_interleave(p), torch.arange(p).repeat(p)], 1)
    model = MLP(p, cfg["d"], cfg["h"])

    depleted_dormant = None
    if cond != "fresh":
        deplete(model, p, cfg["rounds"], seed, steps_per=cfg["deplete_steps"])
        depleted_dormant = dormant_fraction(model, probe, cfg["reset_tau"])[0]

    interv = {"fresh": None, "depleted": None, "depleted_elr": "elr", "depleted_rank": "rank"}[cond]
    r = train_task(model, xtr, ytr, xte, yte, probe, adamw_fn, steps, lr, wd,
                   track=True, interv=interv, rewarm_every=cfg["rewarm_every"],
                   reset_every=cfg["reset_every"], reset_tau=cfg["reset_tau"],
                   log_every=cfg["log_every"], seed=seed)
    r.update(cond=cond, seed=seed, depleted_dormant_at_start=depleted_dormant)
    print(f"  [{cond} s{seed}] grok_step={r['grok_step']} mem_step={r['mem_step']} "
          f"final_test={r['final_test_acc']:.3f} start_dormant={depleted_dormant}")
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--stage", choices=["core", "full"], default="full")
    a = ap.parse_args()

    cfg = dict(p=71, frac=0.5, d=128, h=256, wd=2.0, lr=1e-3, steps=12000,
               rounds=3, deplete_steps=1200, reset_tau=0.025,
               rewarm_every=800, reset_every=800, log_every=100)
    seeds = [0, 1]
    conds = ["fresh", "depleted"]
    if a.stage == "full":
        conds += ["depleted_elr", "depleted_rank"]
    if a.smoke:
        cfg.update(p=31, steps=1500, deplete_steps=300, rounds=2, log_every=50); seeds = [0]

    print(f"config: {cfg}\nconditions: {conds} seeds: {seeds}")
    results = []
    t0 = time.time()
    for cond in conds:
        for s in seeds:
            results.append(run_condition(cond, s, cfg))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "PG.json").write_text(json.dumps(dict(cfg=cfg, results=results), default=float))
    print(f"\nwrote {OUT/'PG.json'}  ({time.time()-t0:.0f}s)")

    # quick verdict
    def med_grok(c):
        gs = [r["grok_step"] for r in results if r["cond"] == c]
        gs = [g for g in gs if g is not None]
        return (sum(gs) / len(gs)) if gs else None
    print("\n=== grok-step by condition (None = never grokked) ===")
    for c in conds:
        print(f"  {c:16s}: mean grok_step = {med_grok(c)}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""v2: fair discriminator -- depletion that ACTUALLY collapses effective rank.

v1 flaw: random-label depletion raised rank (high-rank memorization trap), so the rank-reset
lever had nothing to act on. v2 induces the genuine loss-of-plasticity phenotype via a CONTINUAL
sequence of STRUCTURED modular tasks (varying multiplier s_t: y=(a+s_t*b) mod p), which is known
to collapse active-unit count / effective rank over a long task sequence. We track eRank THROUGH
depletion (the manipulation check) and only trust the discriminator if rank actually dropped.

Levers (head-to-head, kept as ELR-/rank-orthogonal as practical):
  ELR  : re-warm nominal learning rate periodically (weights untouched -> rank-neutral).
  RANK : reset the bottom-k% hidden units by mean|activation| (reinit in / zero out), nominal LR
         unchanged -> restores rank without a global LR change.

Reuses the validated grokking harness. CPU-only, deterministic per seed. UNVERIFIED_HYPOTHESIS.
"""
from __future__ import annotations
import argparse, json, sys, time
from pathlib import Path
import torch, torch.nn as nn, torch.nn.functional as F

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "grokking_2x2"))
from grok_run import MLP, make_data, acc  # noqa: E402
from plasticity_grokking import hidden, effective_rank, dormant_fraction, weight_norm  # noqa: E402

OUT = Path("/home/user/cpullm/output/open_problems/plasticity_grokking")


@torch.no_grad()
def reset_bottomk(model, probe, k_frac, seed):
    """Rank lever: reinit the bottom-k% hidden units by mean|activation| (ReDo-style, LR untouched)."""
    H = hidden(model, probe).abs().mean(0)                 # (h,)
    n = max(1, int(k_frac * H.numel()))
    idx = torch.argsort(H)[:n]
    g = torch.Generator().manual_seed(seed)
    for i in idx.tolist():
        nn.init.kaiming_uniform_(model.fc1.weight[i:i+1, :], a=5 ** 0.5, generator=g)
        model.fc2.weight[:, i] = 0.0
    return int(n)


def deplete_continual(model, p, rounds, seed, steps_per, lr, probe, mode="structured"):
    """Induce loss of plasticity.
    mode='structured': continual STRUCTURED tasks y=(a+s_t*b) mod p (transfers -> aligned rank collapse).
    mode='random'    : continual RANDOM-label tasks (non-transferring -> harmful deficit; v3)."""
    a = torch.arange(p).repeat_interleave(p); b = torch.arange(p).repeat(p)
    ab = torch.stack([a, b], 1)
    g = torch.Generator().manual_seed(seed)
    if mode == "structured":
        coprime = [s for s in range(2, p) if s != 1]
        targets = [(a + coprime[i] * b) % p
                   for i in torch.randperm(len(coprime), generator=g)[:rounds].tolist()]
    else:  # random labels, fresh each round
        targets = [torch.randint(0, p, (p * p,), generator=g) for _ in range(rounds)]
    erank_trace = []
    for y in targets:
        opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.0, betas=(0.9, 0.98))
        for _ in range(steps_per):
            opt.zero_grad(); F.cross_entropy(model(ab), y).backward(); opt.step()
        erank_trace.append(round(effective_rank(model, probe), 1))
    return erank_trace


def train_target(model, xtr, ytr, xte, yte, probe, steps, lr0, wd, interv, cfg, seed):
    opt = torch.optim.AdamW(model.parameters(), lr=lr0, weight_decay=wd, betas=(0.9, 0.98))
    traj, grok_step, mem_step = [], None, None
    for s in range(steps + 1):
        if interv == "elr" and s > 0 and s % cfg["rewarm_every"] == 0:
            for gp in opt.param_groups:
                gp["lr"] = lr0 * cfg["rewarm_mult"]
        if interv == "elr":
            for gp in opt.param_groups:
                gp["lr"] = max(lr0, gp["lr"] * 0.997)
        if interv == "rank" and s > 0 and s % cfg["reset_every"] == 0:
            reset_bottomk(model, probe, cfg["rank_k"], seed=seed + s)
        model.train(); opt.zero_grad()
        loss = F.cross_entropy(model(xtr), ytr); loss.backward(); opt.step()
        if s % cfg["log_every"] == 0:
            tra, tea = acc(model, xtr, ytr), acc(model, xte, yte)
            df, _ = dormant_fraction(model, probe, cfg["reset_tau"])
            traj.append(dict(step=s, train_acc=tra, test_acc=tea, train_loss=loss.item(),
                             erank=effective_rank(model, probe), wnorm=weight_norm(model), dormant=df))
            if mem_step is None and tra >= 0.99: mem_step = s
            if grok_step is None and tea >= 0.90: grok_step = s
            if grok_step is not None and s >= grok_step + 600: break
    return dict(grok_step=grok_step, mem_step=mem_step, final_test_acc=traj[-1]["test_acc"],
                final_train_acc=traj[-1]["train_acc"], trajectory=traj)


def run_condition(cond, seed, cfg):
    torch.manual_seed(seed)
    p = cfg["p"]
    xtr, ytr, xte, yte = make_data(p, cfg["frac"], seed)
    probe = torch.stack([torch.arange(p).repeat_interleave(p), torch.arange(p).repeat(p)], 1)
    model = MLP(p, cfg["d"], cfg["h"])
    erank_trace, start_erank, start_dormant = None, None, None
    if cond != "fresh":
        erank_trace = deplete_continual(model, p, cfg["rounds"], seed, cfg["deplete_steps"],
                                        cfg["deplete_lr"], probe, mode=cfg["deplete_mode"])
        start_erank = effective_rank(model, probe)
        start_dormant = dormant_fraction(model, probe, cfg["reset_tau"])[0]
    interv = {"fresh": None, "depleted": None, "depleted_elr": "elr", "depleted_rank": "rank"}[cond]
    r = train_target(model, xtr, ytr, xte, yte, probe, cfg["steps"], cfg["lr"], cfg["wd"], interv, cfg, seed)
    r.update(cond=cond, seed=seed, depletion_erank_trace=erank_trace,
             start_erank=start_erank, start_dormant=start_dormant)
    print(f"  [{cond} s{seed}] grok={r['grok_step']} final={r['final_test_acc']:.3f} "
          f"start_erank={start_erank} start_dormant={start_dormant} "
          f"erank_trace={erank_trace[:1]+['...']+erank_trace[-1:] if erank_trace else None}")
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--deplete", choices=["structured", "random"], default="structured")
    ap.add_argument("--rounds", type=int, default=None)
    ap.add_argument("--out", default="PG_v2.json")
    a = ap.parse_args()
    cfg = dict(p=71, frac=0.5, d=128, h=256, wd=2.0, lr=1e-3, steps=12000,
               rounds=15, deplete_steps=500, deplete_lr=2e-3, reset_tau=0.025,
               rewarm_every=400, rewarm_mult=5.0, reset_every=400, rank_k=0.25, log_every=100,
               deplete_mode=a.deplete)
    if a.rounds:
        cfg["rounds"] = a.rounds
    seeds = [0, 1]; conds = ["fresh", "depleted", "depleted_elr", "depleted_rank"]
    if a.smoke:
        cfg.update(p=31, steps=1200, rounds=4, deplete_steps=150, log_every=50); seeds = [0]
    print(f"config: {cfg}\nconditions: {conds} seeds: {seeds}")
    t0 = time.time(); results = []
    for cond in conds:
        for s in seeds:
            results.append(run_condition(cond, s, cfg))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / a.out).write_text(json.dumps(dict(cfg=cfg, results=results), default=float))
    print(f"\nwrote {OUT/a.out}  ({time.time()-t0:.0f}s)")
    def mg(c):
        gs = [r["grok_step"] for r in results if r["cond"] == c and r["grok_step"] is not None]
        return round(sum(gs)/len(gs), 1) if gs else None
    print("\n=== grok-step by condition ===")
    for c in conds: print(f"  {c:16s}: {mg(c)}")


if __name__ == "__main__":
    main()

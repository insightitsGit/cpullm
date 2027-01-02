"""Reviewer-requested falsification: is routing driven by geometric SEPARATION specifically, or by
whichever cue is statistically DOMINANT (frequency)? We hold geometry and domain EQUALLY separated
(sep_g = sep_d = 1.0) and instead vary how FREQUENTLY each cue is informative.

Design (symmetric frequency knob, separation matched):
  - geometry cue present (informative) with prob f_g, else that token's geometry block is pure noise.
  - domain cue present with prob f_d; when present label y=<c,W_d>, when absent y=<c,W_base>.
    So routing by domain only helps on domain-present tokens; geometry is ALWAYS useless.
  - f_d fixed at 0.5; sweep f_g. At f_g=f_d=0.5 both cues are matched in BOTH separation and frequency.
Prediction if salience-greedy GENERALIZES to frequency: geometry preference rises with f_g and can
cross 0 (geometry wins routing) once geometry is more frequent than domain, DESPITE being useless and
equally separated. Prediction if routing responds only to separation: preference flat (~matched-salience
value) across f_g. Genuine 1-layer transformer MoE; MI measured only on tokens where each cue is present.
CPU-only. UNVERIFIED_HYPOTHESIS.
"""
from __future__ import annotations
import json, sys, time
from pathlib import Path
import numpy as np
import torch
import torch.nn.functional as F

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import importlib.util
spec = importlib.util.spec_from_file_location("mt", HERE / "moe_transformer.py")
mt = importlib.util.module_from_spec(spec); spec.loader.exec_module(mt)

OUT = Path("/home/user/cpullm/output/open_problems/moe_specialization")
RUNS = OUT / "freq_runs"; RUNS.mkdir(parents=True, exist_ok=True)
SEEDS = list(range(6)); STEPS = 1500


def make_task_freq(G, D, cdim, seed):
    rng = np.random.default_rng(seed + 777)
    gmu = rng.normal(0, 1, (G, G)).astype(np.float32)
    dmu = rng.normal(0, 1, (D, D)).astype(np.float32)
    W = rng.normal(0, 1, (D, cdim)).astype(np.float32); W /= np.linalg.norm(W, axis=1, keepdims=True)
    Wbase = rng.normal(0, 1, cdim).astype(np.float32); Wbase /= np.linalg.norm(Wbase)
    return gmu, dmu, W, Wbase


def sample_freq(gmu, dmu, W, Wbase, f_g, f_d, sep, cdim, B, L, rng):
    G, D = gmu.shape[0], dmu.shape[0]
    g = rng.integers(0, G, (B, L)); d = rng.integers(0, D, (B, L))
    gpres = (rng.random((B, L)) < f_g); dpres = (rng.random((B, L)) < f_d)
    geo = sep * gmu[g] + rng.normal(0, 1, (B, L, G)).astype(np.float32)
    geo = np.where(gpres[..., None], geo, rng.normal(0, 1, (B, L, G)).astype(np.float32))
    dom = sep * dmu[d] + rng.normal(0, 1, (B, L, D)).astype(np.float32)
    dom = np.where(dpres[..., None], dom, rng.normal(0, 1, (B, L, D)).astype(np.float32))
    c = rng.normal(0, 1, (B, L, cdim)).astype(np.float32)
    y_dom = np.einsum("bld,bld->bl", c, W[d]); y_base = np.einsum("bld,d->bl", c, Wbase)
    y = np.where(dpres, y_dom, y_base).astype(np.float32)
    x = np.concatenate([geo, dom, c], -1).astype(np.float32)
    return (torch.tensor(x), torch.tensor(y), torch.tensor(g), torch.tensor(d),
            torch.tensor(gpres), torch.tensor(dpres))


def run(f_g, f_d, seed, expert_sees="content", G=4, D=4, cdim=8, E=8, dmodel=64,
        B=64, L=16, steps=STEPS, lr=2e-3):
    rng = np.random.default_rng(seed); torch.manual_seed(seed)
    gmu, dmu, W, Wbase = make_task_freq(G, D, cdim, seed)
    din = G + D + cdim
    ecd = cdim if expert_sees == "content" else None
    model = mt.TinyMoETransformer(din, dmodel, E=E, expert_content_dim=ecd)
    opt = torch.optim.Adam(model.parameters(), lr=lr)
    for s in range(steps):
        x, y, g, d, gp, dp = sample_freq(gmu, dmu, W, Wbase, f_g, f_d, 1.0, cdim, B, L, rng)
        yh, probs, top = model(x)
        loss = F.mse_loss(yh, y)
        opt.zero_grad(); loss.backward(); opt.step()
    xe, ye, ge, de, gpe, dpe = sample_freq(gmu, dmu, W, Wbase, f_g, f_d, 1.0, cdim, 128, L, rng)
    with torch.no_grad():
        yh, probs, top = model(xe)
    top = top.numpy(); ge = ge.reshape(-1).numpy(); de = de.reshape(-1).numpy()
    gpe = gpe.reshape(-1).numpy().astype(bool); dpe = dpe.reshape(-1).numpy().astype(bool)
    mi_geo = mt.nmi(top[gpe], ge[gpe], E, G) if gpe.sum() > 10 else 0.0
    mi_dom = mt.nmi(top[dpe], de[dpe], E, D) if dpe.sum() > 10 else 0.0
    return dict(f_g=f_g, f_d=f_d, seed=seed, expert_sees=expert_sees,
                MI_domain=mi_dom, MI_geometry=mi_geo, geom_pref=mi_geo - mi_dom,
                task_mse=float(((yh - ye) ** 2).mean()))


def cell(f_g, f_d, seed, es):
    f = RUNS / f"fg{f_g}_fd{f_d}_{es}_s{seed}_st{STEPS}.json"
    if f.exists():
        return json.loads(f.read_text())
    r = run(f_g, f_d, seed, expert_sees=es); f.write_text(json.dumps(r)); return r


def boot(vals, nb=5000, seed=0):
    rng = np.random.default_rng(seed); v = np.asarray(vals, float)
    bs = [v[rng.integers(0, len(v), len(v))].mean() for _ in range(nb)]
    return float(v.mean()), [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]


def main():
    t0 = time.time(); F_D = 0.5; res = {"meta": dict(seeds=SEEDS, steps=STEPS, f_d=F_D,
                 design="matched separation (sep_g=sep_d=1.0); sweep geometry frequency f_g at f_d=0.5")}
    sweep = {}
    for fg in (0.0, 0.25, 0.5, 0.75, 1.0):
        rows = [cell(fg, F_D, s, "content") for s in SEEDS]
        gm, gci = boot([r["geom_pref"] for r in rows])
        dm, dci = boot([r["MI_domain"] for r in rows]); em, eci = boot([r["MI_geometry"] for r in rows])
        mm, mci = boot([r["task_mse"] for r in rows])
        sweep[str(fg)] = {"geom_pref": {"mean": round(gm, 4), "ci95": [round(gci[0], 4), round(gci[1], 4)]},
                          "MI_domain": round(dm, 4), "MI_geometry": round(em, 4),
                          "task_mse": {"mean": round(mm, 4), "ci95": [round(mci[0], 4), round(mci[1], 4)]}}
        print(f"  [{time.time()-t0:5.0f}s] f_g={fg}: pref={gm:+.3f} CI[{gci[0]:.3f},{gci[1]:.3f}] "
              f"MI_dom={dm:.3f} MI_geo={em:.3f} mse={mm:.3f}", flush=True)
    res["frequency_sweep"] = sweep
    lo, hi = sweep["1.0"]["geom_pref"]["ci95"]
    base = sweep["0.5"]["geom_pref"]["mean"]
    res["verdict"] = {
        "geom_pref_at_fg1.0": sweep["1.0"]["geom_pref"],
        "geom_pref_at_matched_fg0.5": sweep["0.5"]["geom_pref"],
        "frequency_shifts_routing": sweep["1.0"]["geom_pref"]["mean"] - sweep["0.0"]["geom_pref"]["mean"],
        "note": "positive frequency_shifts_routing + rising pref => salience-greedy generalizes to frequency"}
    res["runtime_s"] = round(time.time() - t0, 1)
    (OUT / "MOE_FREQUENCY_RESULT.json").write_text(json.dumps(res, indent=1))
    print("\n=== VERDICT ===\n" + json.dumps(res["verdict"], indent=1), flush=True)


if __name__ == "__main__":
    main()

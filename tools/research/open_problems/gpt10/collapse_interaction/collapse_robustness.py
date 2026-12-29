"""Robustness battery for the collapse-accelerator saturation result (reviewer response).

Cheap GMM experiments (numpy only) addressing the review:
  (1) DOSE-RESPONSE SURFACE: vary A (selection keep-fraction q) x B (sample size M) across a grid;
      compute the 2x2 interaction at every (q,M) dose pair. Shows saturation is structural, not a
      single-point artifact.
  (2) MULTI-METRIC: at a base dose, compute the interaction under 4 collapse metrics
      (eff_modes, integer modes_covered, raw class entropy, tail-mode survival). Shows the sign is
      not metric-specific.
  (3) RARE-MODE OVERLAP (mechanism probe): do selection and finite-sampling kill the SAME tail
      modes? Report Jaccard overlap of the lost-mode sets of A_only vs B_only. Evidence CONSISTENT
      WITH (not proof of) the shared-vulnerable-structure reading.

Imports the prototype's GMM helpers. CPU-only, UNVERIFIED_HYPOTHESIS.
"""
from __future__ import annotations
import json, time
from pathlib import Path
import numpy as np
import importlib.util as u

HERE = Path(__file__).resolve().parent
spec = u.spec_from_file_location("ci", HERE / "collapse_interaction.py")
ci = u.module_from_spec(spec); spec.loader.exec_module(ci)
OUT = Path(__file__).resolve().parents[5] / "output" / "open_problems" / "gpt10" / "collapse_interaction"

K = ci.K; GEN = ci.GEN; TRUE_SD = ci.TRUE_SD; MODE_R = ci.MODE_R
RARE = [0, 1, 2]           # the 3 rare/tail modes (see true_centers)


def covered_set(X, C):
    """indices of modes with >=1% mass within MODE_R."""
    n = len(X); s = set()
    for i, c in enumerate(C):
        if (np.sqrt(((X - c) ** 2).sum(1)) <= MODE_R).sum() >= 0.01 * n:
            s.add(i)
    return s


def run_cfg(keep_frac, M, seed):
    """Recursive GMM. keep_frac<1 => selection bias (keep top-density frac). Returns metrics + final covered set."""
    rng = np.random.default_rng(seed)
    C, w = ci.true_centers(rng)
    data = ci.sample_true(rng, M, C, w)
    traj_eff, traj_cov, traj_ent, traj_tail = [], [], [], []
    final_cov = set()
    for g in range(GEN):
        mu, sd, pi = ci.gmm_fit(data, K, rng)
        factor = int(round(1 / keep_frac)) + 1 if keep_frac < 1 else 1
        syn = ci.gmm_sample(mu, sd, pi, M * factor, rng)
        if keep_frac < 1:
            ld = ci.gmm_logdens(mu, sd, pi, syn)
            thr = np.quantile(ld, 1 - keep_frac)
            syn = syn[ld >= thr][:M]
            if len(syn) < M:
                syn = np.concatenate([syn, ci.gmm_sample(mu, sd, pi, M - len(syn), rng)])
        else:
            syn = syn[:M]
        # metrics
        traj_eff.append(ci.eff_modes(syn, C))
        traj_cov.append(ci.modes_covered(syn, C))
        d = np.sqrt(((syn[:, None, :] - C[None]) ** 2).sum(2)); assign = d.argmin(1)
        p = np.bincount(assign, minlength=K).astype(float); p /= p.sum()
        traj_ent.append(float(-(p * np.log(p + 1e-12)).sum()))
        cs = covered_set(syn, C)
        traj_tail.append(len([m for m in RARE if m in cs]))
        final_cov = cs
        data = syn
    return dict(eff=traj_eff[0] - traj_eff[-1], cov=traj_cov[0] - traj_cov[-1],
                ent=traj_ent[0] - traj_ent[-1], tail=traj_tail[0] - traj_tail[-1],
                lost=set(range(K)) - final_cov)


def interaction_ci(vals):
    v = np.array(vals, float); rng = np.random.default_rng(0)
    boot = [v[rng.integers(0, len(v), len(v))].mean() for _ in range(5000)]
    return float(v.mean()), (float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5)))


def main():
    t0 = time.time()
    res = {}

    # (1) dose-response surface on eff metric
    Qs = [1.0, 0.75, 0.5, 0.25]          # A: keep-fraction (1.0 = no selection)
    Ms = [2000, 1000, 500, 250]          # B: sample size (2000 = no finite-sampling)
    SEEDS_G = list(range(12))
    cell = {}                             # (q,M)->list of eff-loss per seed
    for q in Qs:
        for M in Ms:
            cell[(q, M)] = [run_cfg(q, M, s)["eff"] for s in SEEDS_G]
    base = np.array(cell[(1.0, 2000)])
    surface = []
    for q in Qs[1:]:
        for M in Ms[1:]:
            dA = np.array(cell[(q, 2000)]) - base
            dB = np.array(cell[(1.0, M)]) - base
            dAB = np.array(cell[(q, M)]) - base
            im, ci95 = interaction_ci(dAB - (dA + dB))
            surface.append(dict(keep_frac=q, M=M, interaction=im, ci95=ci95,
                                dA=float(dA.mean()), dB=float(dB.mean()), dAB=float(dAB.mean())))
    res["dose_response_surface"] = dict(Qs=Qs, Ms=Ms, seeds=len(SEEDS_G), cells=surface,
        n_subadditive=sum(1 for c in surface if c["ci95"][1] < 0),
        n_total=len(surface),
        mean_eff_loss={f"q{q}_M{M}": float(np.mean(cell[(q, M)])) for q in Qs for M in Ms})
    print(f"(1) dose-response: {res['dose_response_surface']['n_subadditive']}/"
          f"{len(surface)} grid cells sub-additive (CI<0)  ({time.time()-t0:.0f}s)", flush=True)

    # (2) multi-metric interaction at base dose (q=0.5 selection, M=250 finite)
    SEEDS = list(range(24))
    q0, M0 = 0.5, 250
    cells = {"neither": (1.0, 2000), "A": (q0, 2000), "B": (1.0, M0), "AB": (q0, M0)}
    runs = {c: [run_cfg(q, M, s) for s in SEEDS] for c, (q, M) in cells.items()}
    mm = {}
    for metric in ("eff", "cov", "ent", "tail"):
        g = {c: np.array([r[metric] for r in runs[c]], float) for c in cells}
        dA = g["A"] - g["neither"]; dB = g["B"] - g["neither"]; dAB = g["AB"] - g["neither"]
        im, ci95 = interaction_ci(dAB - (dA + dB))
        mm[metric] = dict(interaction=im, ci95=ci95, dA=float(dA.mean()),
                          dB=float(dB.mean()), dAB=float(dAB.mean()),
                          verdict="sub-additive" if ci95[1] < 0 else
                                  "super-additive" if ci95[0] > 0 else "additive")
    res["multi_metric"] = dict(base_dose=dict(keep_frac=q0, M=M0), seeds=len(SEEDS), metrics=mm)
    print("(2) multi-metric interaction signs:",
          {k: v["verdict"] for k, v in mm.items()}, flush=True)

    # (3) rare-mode overlap: do A and B kill the same modes?
    jac, jac_tail = [], []
    for s in SEEDS:
        la = runs["A"][s]["lost"]; lb = runs["B"][s]["lost"]
        if la | lb:
            jac.append(len(la & lb) / len(la | lb))
        ta = la & set(RARE); tb = lb & set(RARE)
        if ta | tb:
            jac_tail.append(len(ta & tb) / len(ta | tb))
    res["rare_mode_overlap"] = dict(
        mean_jaccard_all_modes=float(np.mean(jac)) if jac else None,
        mean_jaccard_tail_modes=float(np.mean(jac_tail)) if jac_tail else None,
        n_seeds=len(SEEDS),
        note="high overlap is CONSISTENT WITH (not proof of) accelerators attacking the same modes")
    print(f"(3) rare-mode overlap: all-modes Jaccard="
          f"{res['rare_mode_overlap']['mean_jaccard_all_modes']}, "
          f"tail Jaccard={res['rare_mode_overlap']['mean_jaccard_tail_modes']}", flush=True)

    res["runtime_s"] = round(time.time() - t0, 1)
    (OUT / "ROBUSTNESS.json").write_text(json.dumps(res, indent=1))
    print("wrote", OUT / "ROBUSTNESS.json", f"({res['runtime_s']}s)")


if __name__ == "__main__":
    main()

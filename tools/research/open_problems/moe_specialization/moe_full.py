"""Full MoE geometry-vs-domain experiment (multi-seed, bootstrap CIs).

Finding under test: at matched cue salience, MoE top-1 routing preferentially tracks input GEOMETRY
over the task-relevant DOMAIN, at a task cost; and (secondary) load-balancing modulates this.

Parts:
  (0) Positive controls: domain-dominant and geometry-dominant anchors (router CAN do either).
  (1) Salience sweep sep_g in {0.5,1,2,4} at sep_d=1 (balance off): the geometry-takeover curve.
  (2) 2x2 salience {matched, geo-salient} x balancing {off,on}: geometry-preference + balancing effect.
Metric: geom_pref = MI_geometry - MI_domain (normalized MI to each ground-truth factor); >0 means
routing tracks useless geometry more than task-relevant domain. Bootstrap 95% CI over seeds.
CPU-only, UNVERIFIED_HYPOTHESIS.
"""
from __future__ import annotations
import json, sys, time
from pathlib import Path
import numpy as np

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import importlib.util
spec = importlib.util.spec_from_file_location("gvd", HERE / "moe_geom_vs_domain.py")
gvd = importlib.util.module_from_spec(spec); spec.loader.exec_module(gvd)

OUT = Path("/home/user/cpullm/output/open_problems/moe_specialization")
OUT.mkdir(parents=True, exist_ok=True)
SEEDS = list(range(10))
STEPS = 3000


def cells(sep_g, sep_d, balance, seeds=SEEDS):
    rows = [gvd.run(sep_g, sep_d, balance, s, steps=STEPS) for s in seeds]
    for r in rows:
        r["geom_pref"] = r["MI_geometry"] - r["MI_domain"]
    return rows


def boot(vals, nb=5000, seed=0):
    rng = np.random.default_rng(seed); v = np.asarray(vals, float)
    bs = [v[rng.integers(0, len(v), len(v))].mean() for _ in range(nb)]
    return float(v.mean()), [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]


def summ(rows, key):
    m, ci = boot([r[key] for r in rows])
    return {"mean": round(m, 4), "ci95": [round(ci[0], 4), round(ci[1], 4)]}


def main():
    t0 = time.time(); res = {"meta": dict(seeds=SEEDS, steps=STEPS,
                             design="router sees geo+dom cues; experts see content only; y depends on domain")}

    # (0) controls
    dom_ctrl = cells(0.5, 8.0, False)
    geo_ctrl = cells(8.0, 0.5, False)
    res["controls"] = {
        "domain_dominant(sep_g0.5,sep_d8)": {k: summ(dom_ctrl, k) for k in ("MI_domain", "MI_geometry", "task_mse")},
        "geometry_dominant(sep_g8,sep_d0.5)": {k: summ(geo_ctrl, k) for k in ("MI_domain", "MI_geometry", "task_mse")},
    }
    print(f"controls done ({time.time()-t0:.0f}s)", flush=True)

    # (1) salience sweep
    sweep = {}
    for sg in (0.5, 1.0, 2.0, 4.0):
        rows = cells(sg, 1.0, False)
        sweep[str(sg)] = {k: summ(rows, k) for k in ("MI_domain", "MI_geometry", "geom_pref", "task_mse")}
        print(f"  sweep sep_g={sg}: geom_pref={sweep[str(sg)]['geom_pref']['mean']:+.3f} "
              f"CI{sweep[str(sg)]['geom_pref']['ci95']} ({time.time()-t0:.0f}s)", flush=True)
    res["salience_sweep"] = sweep

    # (2) 2x2 salience x balancing
    grid = {}
    for name, (sg, sd) in (("matched", (1.0, 1.0)), ("geo_salient", (4.0, 1.0))):
        for bal in (False, True):
            rows = cells(sg, sd, bal)
            grid[f"{name}_bal{int(bal)}"] = {k: summ(rows, k) for k in ("MI_domain", "MI_geometry", "geom_pref", "task_mse")}
    # balancing effect on geom_pref, per regime (paired per seed)
    def paired_delta(sg, sd):
        off = {r["seed"]: r for r in cells(sg, sd, False)}
        on = {r["seed"]: r for r in cells(sg, sd, True)}
        d = [on[s]["geom_pref"] - off[s]["geom_pref"] for s in off]
        return boot(d)
    be_m = {}
    for name, (sg, sd) in (("matched", (1.0, 1.0)), ("geo_salient", (4.0, 1.0))):
        m, ci = paired_delta(sg, sd)
        be_m[name] = {"balancing_effect_on_geom_pref": round(m, 4), "ci95": [round(ci[0], 4), round(ci[1], 4)]}
    res["grid_2x2"] = grid
    res["balancing_effect"] = be_m

    # verdict
    gp_matched = sweep["1.0"]["geom_pref"]
    res["verdict"] = {
        "matched_salience_geom_pref": gp_matched,
        "routes_geometry_over_domain_at_matched_salience": gp_matched["ci95"][0] > 0,
        "note": ("At matched salience, routing tracks geometry MORE than the task-relevant domain "
                 "(geom_pref CI excludes 0 and is positive)" if gp_matched["ci95"][0] > 0 else
                 "No net geometry preference at matched salience (CI includes 0)"),
    }
    res["runtime_s"] = round(time.time() - t0, 1)
    (OUT / "MOE_RESULT.json").write_text(json.dumps(res, indent=1))
    print("\n=== VERDICT ===", flush=True)
    print(json.dumps(res["verdict"], indent=1), flush=True)
    print("balancing effect:", json.dumps(be_m, indent=1), flush=True)
    print(f"(runtime {res['runtime_s']}s)", flush=True)


if __name__ == "__main__":
    main()

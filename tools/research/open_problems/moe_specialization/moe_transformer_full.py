"""Full T2 transformer-MoE hardening: resumable multi-seed sweep + bootstrap CIs.

Replicates the three toy findings in a genuine 1-layer transformer MoE:
 (1) matched-salience null / salience-takeover curve  (core claim) -- both expert-capacity modes
 (2) task cost of geometry capture                     -- bracketed by expert_sees {content, full}
 (3) load-balancing disperses without specializing     -- content mode (where routing is costly)
Per-run JSON cache under runs/; re-running skips finished cells, so it survives the background cap.
CPU-only. UNVERIFIED_HYPOTHESIS.
"""
from __future__ import annotations
import json, sys, time, hashlib
from pathlib import Path
import numpy as np

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import importlib.util
spec = importlib.util.spec_from_file_location("mt", HERE / "moe_transformer.py")
mt = importlib.util.module_from_spec(spec); spec.loader.exec_module(mt)

OUT = Path("/home/user/cpullm/output/open_problems/moe_specialization")
RUNS = OUT / "tf_runs"; RUNS.mkdir(parents=True, exist_ok=True)
SEEDS = list(range(6))
STEPS = 1500


def cell(sep_g, sep_d, balance, seed, expert_sees):
    key = f"g{sep_g}_d{sep_d}_b{int(balance)}_{expert_sees}_s{seed}_st{STEPS}"
    f = RUNS / (key + ".json")
    if f.exists():
        return json.loads(f.read_text())
    r = mt.run(sep_g, sep_d, balance, seed, expert_sees=expert_sees, steps=STEPS)
    r["geom_pref"] = r["MI_geometry"] - r["MI_domain"]
    f.write_text(json.dumps(r)); return r


def many(sep_g, sep_d, balance, expert_sees, seeds=SEEDS):
    return [cell(sep_g, sep_d, balance, s, expert_sees) for s in seeds]


def boot(vals, nb=5000, seed=0):
    rng = np.random.default_rng(seed); v = np.asarray(vals, float)
    bs = [v[rng.integers(0, len(v), len(v))].mean() for _ in range(nb)]
    return float(v.mean()), [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]


def summ(rows, key):
    m, ci = boot([r[key] for r in rows]); return {"mean": round(m, 4), "ci95": [round(ci[0], 4), round(ci[1], 4)]}


def main():
    t0 = time.time(); res = {"meta": dict(seeds=SEEDS, steps=STEPS, model="1-layer transformer, top-1 MoE, 8 experts")}
    done = 0

    def tick(label):
        nonlocal done; done += 1
        print(f"  [{time.time()-t0:5.0f}s] {label}", flush=True)

    for es in ("content", "full"):
        block = {}
        # controls
        dom = many(0.5, 8.0, False, es); tick(f"{es} control-domain")
        geo = many(8.0, 0.5, False, es); tick(f"{es} control-geometry")
        block["controls"] = {
            "domain_dominant": {k: summ(dom, k) for k in ("MI_domain", "MI_geometry", "task_mse")},
            "geometry_dominant": {k: summ(geo, k) for k in ("MI_domain", "MI_geometry", "task_mse")}}
        # salience sweep
        sweep = {}
        for sg in (0.5, 1.0, 2.0, 4.0):
            rows = many(sg, 1.0, False, es); tick(f"{es} sweep sep_g={sg}")
            sweep[str(sg)] = {k: summ(rows, k) for k in ("MI_domain", "MI_geometry", "geom_pref", "task_mse")}
        block["salience_sweep"] = sweep
        # 2x2 balancing
        grid = {}
        for name, (sg, sd) in (("matched", (1.0, 1.0)), ("geo_salient", (4.0, 1.0))):
            for bal in (False, True):
                rows = many(sg, sd, bal, es); tick(f"{es} grid {name} bal{int(bal)}")
                grid[f"{name}_bal{int(bal)}"] = {k: summ(rows, k) for k in ("MI_domain", "MI_geometry", "geom_pref", "task_mse")}
        # paired balancing effect
        beff = {}
        for name, (sg, sd) in (("matched", (1.0, 1.0)), ("geo_salient", (4.0, 1.0))):
            off = {r["seed"]: r for r in many(sg, sd, False, es)}
            on = {r["seed"]: r for r in many(sg, sd, True, es)}
            m, ci = boot([on[s]["geom_pref"] - off[s]["geom_pref"] for s in off])
            beff[name] = {"mean": round(m, 4), "ci95": [round(ci[0], 4), round(ci[1], 4)]}
        block["grid_2x2"] = grid; block["balancing_effect"] = beff
        gp = sweep["1.0"]["geom_pref"]
        block["matched_salience_verdict"] = {
            "geom_pref": gp,
            "no_intrinsic_geometry_bias": gp["ci95"][0] <= 0 <= gp["ci95"][1]}
        res[es] = block
        (OUT / "MOE_TRANSFORMER_RESULT.json").write_text(json.dumps(res, indent=1))
        print(f"== {es} done ==", flush=True)

    res["runtime_s"] = round(time.time() - t0, 1)
    (OUT / "MOE_TRANSFORMER_RESULT.json").write_text(json.dumps(res, indent=1))
    print("\n=== MATCHED-SALIENCE VERDICTS (core claim) ===", flush=True)
    for es in ("content", "full"):
        print(f"  {es}: {json.dumps(res[es]['matched_salience_verdict'])}", flush=True)
    print(f"runtime {res['runtime_s']}s", flush=True)


if __name__ == "__main__":
    main()

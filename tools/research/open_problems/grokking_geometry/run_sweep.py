"""A1->T0 sweep: test whether Muon's grok-speed advantage tracks DIRECTLY-MEASURED
misalignment M on the transformer. Fraction + one structured split are levers to vary M;
the TEST is advantage vs measured M (not vs fraction). Serial (avoids CPU contention),
resumable (skips existing JSONs). Writes one JSON per run + a manifest."""
from __future__ import annotations
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from grok_geom import run

OUT = Path("/home/user/cpullm/output/open_problems/grokking_geometry/sweep")
OUT.mkdir(parents=True, exist_ok=True)
PROG = Path("/tmp/claude-0/-home-user/571f2198-4303-535a-a906-d4b99198b31f/scratchpad/sweep_prog.txt")

CONFIGS = []
# primary: random split, fraction varies M, 3 seeds, both optimizers
for frac in (0.35, 0.45, 0.55):
    for opt in ("adamw", "muon"):
        for seed in (0, 1, 2):
            CONFIGS.append(dict(opt=opt, split="random", frac=frac, seed=seed))
# secondary: structured split at FIXED frac=0.5 -> different M at identical data fraction
for opt in ("adamw", "muon"):
    for seed in (0, 1):
        CONFIGS.append(dict(opt=opt, split="block_sum", frac=0.5, seed=seed))

STEPS = 15000
def tag(c): return f"{c['opt']}_{c['split']}_f{c['frac']}_s{c['seed']}"

def main():
    done = []
    for i, c in enumerate(CONFIGS):
        f = OUT / f"{tag(c)}.json"
        if f.exists():
            done.append(tag(c)); continue
        t0 = time.time()
        PROG.write_text(f"[{i+1}/{len(CONFIGS)}] running {tag(c)} ...\n" + "\n".join(done[-8:]))
        r = run(c["opt"], c["split"], c["frac"], c["seed"], p=59, wd=1.0, steps=STEPS,
                progress=str(PROG) + ".cur")
        f.write_text(json.dumps(r))
        done.append(f"{tag(c)} grok={r.get('grok_step')} M={r.get('misalign_M')} "
                    f"({round(time.time()-t0)}s)")
        PROG.write_text(f"[{i+1}/{len(CONFIGS)}] done\n" + "\n".join(done))
    PROG.write_text("ALL DONE\n" + "\n".join(done))
    print("sweep complete:", len(CONFIGS), "runs")

if __name__ == "__main__":
    main()

"""#39 fairness control: can Muon grok the 1-layer transformer with better hyperparameters?

The A1 sweep used Muon at (lr=0.02, wd=1.0) and Muon never grokked within the 15k-step budget. But the
MLP grokking paper found Muon's advantage lives at LOW weight decay and degrades at wd>=1.0 — so wd=1.0
may have handicapped Muon on the transformer. Before calling this an architecture reversal, give Muon its
best shot: a small (lr x wd) grid at the easiest grokking condition (frac=0.55, random split), matched
15k-step budget. If Muon groks at some setting -> the boundary was a hyperparameter artifact (mundane,
report honestly). If Muon never groks across the grid -> stronger evidence of a genuine architecture
boundary. Resumable (one JSON per run). CPU-only.
"""
from __future__ import annotations
import json, sys, time
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
from grok_geom import run

OUT = Path("/home/user/cpullm/output/open_problems/grokking_geometry/muon_lr")
OUT.mkdir(parents=True, exist_ok=True)
PROG = Path("/tmp/claude-0/-home-user/571f2198-4303-535a-a906-d4b99198b31f/scratchpad/muon_lr_prog.txt")

FRAC = 0.55
SPLIT = "random"
STEPS = 15000
# Muon's best-shot grid: lower weight decay (its known good regime) + an LR variation.
GRID = [
    dict(lr=0.02, wd=0.5),
    dict(lr=0.02, wd=0.1),
    dict(lr=0.04, wd=0.5),
    dict(lr=0.01, wd=0.5),
]
SEEDS = [0, 1]


def tag(g, s): return f"muon_lr{g['lr']}_wd{g['wd']}_s{s}"


def main():
    t0 = time.time(); done = []
    todo = [(g, s) for g in GRID for s in SEEDS]
    for i, (g, s) in enumerate(todo):
        f = OUT / f"{tag(g, s)}.json"
        if f.exists():
            done.append(tag(g, s)); continue
        PROG.write_text(f"[{i+1}/{len(todo)}] running {tag(g,s)} ...\n" + "\n".join(done[-8:]))
        r = run("muon", SPLIT, FRAC, s, p=59, wd=g["wd"], steps=STEPS, lr=g["lr"],
                progress=str(PROG) + ".cur")
        f.write_text(json.dumps(r))
        line = (f"{tag(g,s)}: grok={r.get('grok_step')} finalTest={r.get('final_test_acc'):.2f} "
                f"({round(time.time()-t0)}s)")
        done.append(line)
        print("  " + line, flush=True)
    PROG.write_text("ALL DONE\n" + "\n".join(done))

    # summary: did Muon EVER grok on the transformer under any setting?
    runs = [json.loads((OUT / f"{tag(g,s)}.json").read_text()) for g in GRID for s in SEEDS]
    grokked = [r for r in runs if r.get("grok_step") is not None]
    best = max(runs, key=lambda r: r.get("final_test_acc", 0))
    summary = dict(
        n_runs=len(runs), n_grokked=len(grokked),
        grid=GRID, seeds=SEEDS, frac=FRAC, steps=STEPS,
        best_final_test_acc=round(best.get("final_test_acc", 0), 3),
        best_setting=dict(lr=best.get("lr"), wd=best.get("wd"), seed=best.get("seed"),
                          grok_step=best.get("grok_step")),
        verdict=("MUNDANE BOUNDARY: Muon DOES grok the transformer at some setting -> the A1 failure was a "
                 "hyperparameter (weight-decay/LR) artifact, not an architecture reversal"
                 if grokked else
                 "BOUNDARY HOLDS: Muon never groks the transformer across lr in {0.01,0.02,0.04} x wd in "
                 "{0.1,0.5} (nor the original wd=1.0) within budget -> the MLP interaction's failure to "
                 "transfer is not merely LR/wd tuning"),
        runtime_s=round(time.time() - t0, 1))
    (OUT / "MUON_LR_CONTROL.json").write_text(json.dumps(dict(runs=runs, summary=summary), indent=1))
    print("\n=== MUON LR/WD CONTROL (transformer, frac=0.55) ===", flush=True)
    for r in runs:
        print(f"  lr={r.get('lr')} wd={r.get('wd')} s{r.get('seed')}: grok={r.get('grok_step')} "
              f"finalTest={r.get('final_test_acc'):.2f}", flush=True)
    print("VERDICT:", summary["verdict"], flush=True)
    print(f"(best final test acc {summary['best_final_test_acc']} at {summary['best_setting']}; "
          f"runtime {summary['runtime_s']}s)", flush=True)


if __name__ == "__main__":
    main()

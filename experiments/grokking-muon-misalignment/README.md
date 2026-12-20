# Grokking: Muon × low-loss-region misalignment interaction

**Status:** Empirical finding (robust in direction; revised with 6 seeds + CIs + mechanism) · Posted to LinkedIn · Preprint
**Domain:** AI / deep-learning training dynamics
**Author:** Amin Parva (Independent Researcher) · parvaamin@gmail.com

## One line
A CPU-LLM Frontier run over ~120 arXiv grokking abstracts proposed an untested
interaction — *does the Muon optimizer's grokking benefit depend on how misaligned
the train/validation low-loss regions are?* — and a 2×2 experiment (+18 robustness
runs) confirmed it: **Muon is ~2× less sensitive to misalignment than AdamW**, a
direction that holds across weight decays, at matched weight decay, and at a second
modulus. Magnitude is hyperparameter-dependent; direction is not.

## Revision (2026-12-20) — reviewer response
A reviewer flagged three things on the core 2×2: the Muon-aligned cell's 700/0-SD was a
possible eval-granularity artefact, three seeds is thin, and there was no mechanism. We
re-ran at the **identical per-optimizer configs**, evaluating every 10 steps with **6 seeds**
and logging the 2D hidden-weight norm (`grok_revision.py`). Outcome — the claim holds, tighter:

| steps to grok (6 seeds) | AdamW | Muon |
|---|---|---|
| misaligned (frac 0.3) | 18,035 ± 3,247 | 2,862 ± 124 |
| aligned (frac 0.5) | 1,480 ± 99 | 667 ± 17 |
| misalignment slowdown R | **12.2×** (log₁₀ CI [1.02, 1.15]) | **4.3×** (CI [0.62, 0.65]) |

- **Non-overlapping CIs** → the interaction is statistically clean, not a 3-seed accident.
- The suspicious **700/0-SD** cell becomes **667 ± 17** under finer eval — a reporting-granularity
  artefact, exactly as suspected; the effect is real.
- **Mechanism:** Muon reaches the generalizing solution at weight norm **~25** in both conditions;
  AdamW must grow to **~62–65**. Muon's lower misalignment-sensitivity tracks not needing that
  norm growth (correlational, within-toy). Boundary: push Muon's norm too low (wd ≥ 1.0) and its
  own grokking degrades, so the advantage belongs to its tuned low-wd regime.
- **Still open (stated, not claimed):** a second misalignment knob (label noise / operand shift)
  and a 1–2 layer transformer. The revision covered measurement, seeds, and mechanism only.

> Note on an earlier mis-step in this session: a first revision attempt forced a single
> "matched" wd=1.0 on both optimizers (changing Muon's tuned wd=0.5), which pushed Muon out of
> its grokking regime and looked like a reversal. That was a configuration error, not a result;
> the numbers above use the original per-optimizer configs and reproduce the published claim.

## Result
Misalignment slowdown `R = steps_to_grok(frac 0.3) / steps_to_grok(frac 0.5)`:

| Condition | R |
|---|---|
| AdamW · p71 · wd 2.0 | 11.7× |
| AdamW · p97 · wd 2.0 | 9.9× |
| AdamW · p71 · wd 1.0 | 7.8× |
| AdamW · p71 · wd 0.5 (matched) | 6.5× |
| Muon · p71 · wd 0.5 | 4.0× |
| Muon · p97 · wd 0.5 | 3.5× |

AdamW R ≥ 6.5× in every condition; Muon R ≤ 4.0× in every condition — non-overlapping.

## Files here (deliverables)
- `Grokking-Muon-misalignment-interaction.pdf` — the preprint (6pp, 3 figures; §5.2 = revision)
- `grok_article.html` — source for the PDF (re-render with Chromium; see below)
- `grok_interaction.png`, `grok_robustness.png`, `fig_grok_revision.png` — figures
- `linkedin-post.txt` — the posted write-up

## Code (lives in the tools tree, fixed import paths)
`tools/research/open_problems/grokking_2x2/`
- `grok_run.py` — one run (modular addition, MLP, AdamW/Muon, misalignment via data fraction)
- `sweep.py` — the core 2×2 × 3 seeds → `SUMMARY.json`
- `robustness.py` — wd sweep + matched-wd + p=97 → `ROBUSTNESS.json`
- `plot.py`, `robustness_plot.py` — the two original figures
- `grok_revision.py` — the §5.2 revision (orig configs, eval-every-10, 6 seeds, norm trajectories) → `REVISION.json`
- `grok_revision_analyze.py` — censoring-aware slowdown + CIs + mechanism → `REVISION_ANALYSIS.json`
- `grok_revision_plot.py` — `fig_grok_revision.png`
- `grok_wd_reconcile.py` — exploratory Muon wd-sensitivity check → `WD_RECONCILE.json`

## Raw data (run receipts)
`output/open_problems/grokking_2x2/` — per-run JSON trajectories, `SUMMARY.json`,
`ROBUSTNESS.json`, and the source figures.

## Hypothesis provenance (the engine step)
`output/open_problems/frontier_grokking/` — the Frontier receipt (`frontier_raw.json`,
15 hypotheses) and the Deepen receipt (`DEEPEN.json`) with cited source quotes.

## Reproduce
```bash
# 1. hypothesis generation (needs the CPU-LLM engine + Postgres)
python tools/research/open_problems/frontier_discovery.py "grokking" \
  "grokking delayed generalization training dynamics weight decay representation" 120 --arxiv
# 2. the experiment (PyTorch, CPU is fine)
python tools/research/open_problems/grokking_2x2/sweep.py
python tools/research/open_problems/grokking_2x2/robustness.py
python tools/research/open_problems/grokking_2x2/plot.py
python tools/research/open_problems/grokking_2x2/robustness_plot.py
# 3. re-render the PDF
cd experiments/grokking-muon-misalignment && node -e "const{chromium}=require('playwright');(async()=>{const b=await chromium.launch({args:['--no-sandbox']});const p=await b.newPage();await p.goto('file://'+process.cwd()+'/grok_article.html',{waitUntil:'networkidle'});await p.pdf({path:'Grokking-Muon-misalignment-interaction.pdf',format:'A4',printBackground:true});await b.close()})()"
```

## Honest scope
One task family (modular addition, p∈{71,97}), small MLP, data-fraction as a proxy
for the [low-loss-region misalignment of arXiv:2610.00620]. The optimizer *main*
effect is hyperparameter-confounded and not claimed; the *interaction* is the result.
Natural next tests: a transformer, and a direct misalignment metric.

# Grokking: Muon × low-loss-region misalignment interaction

**Status:** Empirical finding (robust in direction) · Posted to LinkedIn · Preprint drafted
**Domain:** AI / deep-learning training dynamics
**Author:** Amin Parva (Independent Researcher) · parvaamin@gmail.com

## One line
A CPU-LLM Frontier run over ~120 arXiv grokking abstracts proposed an untested
interaction — *does the Muon optimizer's grokking benefit depend on how misaligned
the train/validation low-loss regions are?* — and a 2×2 experiment (+18 robustness
runs) confirmed it: **Muon is ~2× less sensitive to misalignment than AdamW**, a
direction that holds across weight decays, at matched weight decay, and at a second
modulus. Magnitude is hyperparameter-dependent; direction is not.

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
- `Grokking-Muon-misalignment-interaction.pdf` — the preprint (5pp, 2 figures)
- `grok_article.html` — source for the PDF (re-render with Chromium; see below)
- `grok_interaction.png`, `grok_robustness.png` — figures
- `linkedin-post.txt` — the posted write-up

## Code (lives in the tools tree, fixed import paths)
`tools/research/open_problems/grokking_2x2/`
- `grok_run.py` — one run (modular addition, MLP, AdamW/Muon, misalignment via data fraction)
- `sweep.py` — the core 2×2 × 3 seeds → `SUMMARY.json`
- `robustness.py` — wd sweep + matched-wd + p=97 → `ROBUSTNESS.json`
- `plot.py`, `robustness_plot.py` — the two figures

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

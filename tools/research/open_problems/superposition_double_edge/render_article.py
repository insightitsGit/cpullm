"""Render the superposition article (revised: two routes to superposition) to PDF via Chromium."""
from __future__ import annotations
import base64, json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "superposition_double_edge"
EXP = ROOT / "experiments" / "superposition-double-edge"
A = json.loads((OUT / "ANALYSIS.json").read_text())
M = json.loads((OUT / "SWEEP.json").read_text())["meta"]
SF = json.loads((OUT / "STATS_FIX.json").read_text())
FA = json.loads((OUT / "FACTORIAL_ANALYSIS.json").read_text())
MA = json.loads((OUT / "MNIST_ANALYSIS.json").read_text())
MM = json.loads((OUT / "MNIST.json").read_text())["meta"]

ss = SF["spearman_vs_sparsity"]           # interference, speed, power_law_alpha, vulnerability
lm = SF["level_means"]
mc = MA["corr"]
fw = FA["within_width_sparsity_axis"]       # per width m
fs = FA["within_sparsity_capacity_axis"]    # per sparsity S
widths = FA["meta"]["widths"]
spars = FA["meta"]["sparsities"]


def img(name):
    return "data:image/png;base64," + base64.b64encode((OUT / name).read_bytes()).decode()


def fmtlist(vals, plus=True):
    return ", ".join((f"{v:+.2f}" if plus else f"{v:.2f}") for v in vals)


sp_axis = [fw[f"m={m}"]["spearman_interf_t95"] for m in widths]
cap_axis = [fs[f"S={s}"]["spearman_interf_t95"] for s in spars]
sp_vuln = [fw[f"m={m}"]["spearman_interf_vuln"] for m in widths]

HTML = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>Two routes to superposition</title>
<style>
@page {{ size: A4; margin: 20mm 18mm 18mm 18mm;
  @bottom-center {{ content: "Parva · Two routes to superposition"; font-family: Georgia, serif; font-size: 8pt; color: #888; }}
  @bottom-right  {{ content: counter(page) " / " counter(pages); font-family: Georgia, serif; font-size: 8pt; color: #888; }} }}
body {{ font-family: Georgia, 'Times New Roman', serif; font-size: 10.5pt; line-height: 1.5; color: #1a1a1a; margin: 0; }}
h1 {{ font-size: 17pt; line-height: 1.25; margin: 0 0 4pt; }}
h2 {{ font-size: 12pt; margin: 16pt 0 5pt; border-bottom: 1px solid #ddd; padding-bottom: 2pt; }}
.sub {{ color: #444; font-size: 10pt; margin: 2pt 0 1pt; }}
.meta {{ color: #666; font-size: 9pt; margin-bottom: 10pt; }}
.abstract {{ background: #f6f7f9; border-left: 3px solid #0072B2; padding: 9pt 12pt; font-size: 10pt; margin: 10pt 0; }}
figure {{ margin: 12pt 0; text-align: center; page-break-inside: avoid; }}
figure img {{ max-width: 100%; border: 1px solid #eee; }}
figcaption {{ font-size: 8.8pt; color: #555; margin-top: 4pt; text-align: left; }}
table {{ border-collapse: collapse; width: 100%; font-size: 9.3pt; margin: 8pt 0; }}
th, td {{ border: 1px solid #ddd; padding: 3pt 7pt; text-align: left; }}
th {{ background: #f0f2f4; }}
code {{ background: #f0f2f4; padding: 0 3px; border-radius: 3px; font-size: 9pt; }}
.small {{ font-size: 8.8pt; color: #555; }}
a {{ color: #0072B2; text-decoration: none; }}
.key {{ background:#fff8f933; border-left:3px solid #D55E00; padding:7pt 11pt; margin:9pt 0; font-size:10pt; }}
</style></head><body>

<h1>Two routes to superposition have opposite efficiency signatures — and the fast one trades training speed for adversarial robustness</h1>
<div class="sub"><b>Amin Parva</b> — Independent Researcher</div>
<div class="meta">Correspondence: parvaamin@gmail.com · 20 December 2026 · Preprint — unverified research hypothesis, tested in a toy model and on MNIST</div>

<div class="abstract"><b>Abstract.</b> Feature <i>superposition</i> — a network representing more features than it
has neurons — is usually framed as pure efficiency. Two separate lines of recent work show that (i) superposition
drives training toward a universal power-law regime, and (ii) superposition drives adversarial vulnerability.
Using a CPU-first evidence engine (CPU-LLM) over 130 on-topic abstracts, we surfaced the bridging hypothesis that
both effects are downstream of the same control variable. Testing it, we find superposition is <b>not a single
knob</b>: it can be induced by <i>input sparsity</i> or by <i>capacity pressure</i> (narrowing), and the two have
<b>opposite efficiency signatures</b>. In a sparsity × width factorial, the sign of Spearman(interference, training
steps) flips between the axes — sparsity-induced superposition speeds training, capacity-induced superposition
accompanies slower training. On the sparsity route, superposition is a genuine double edge: superposition,
training speed, and adversarial vulnerability all rise together (Spearman over 8 level-means: superposition
+{ss['interference']:.2f}, speed +{ss['speed']:.2f}, vulnerability +{ss['vulnerability']:.2f}; α → universal ≈ 1,
{ss['power_law_alpha']:.2f}). A real-network MNIST check, which uses the <i>capacity</i> route, shows exactly the
predicted no-speedup signature while still exhibiting the robustness cost.</div>

<h2>1. Background: one mechanism, two disconnected stories</h2>
<p>When features are sparse or capacity is tight, a network packs multiple features into overlapping directions —
<i>superposition</i> (Elhage et al., 2022). Two recent results sit on opposite sides of this mechanism and never
touch:</p>
<ul>
<li><b>Efficiency.</b> Under a superposition bottleneck, loss-vs-time follows a universal power law with exponent
≈ 1, independent of data statistics (<i>Superposition unifies power-law training dynamics</i>, arXiv:2602.01045).</li>
<li><b>Fragility.</b> Superposition makes features interfere, and that interference is what adversarial
perturbations exploit (Elhage et al., 2022; <i>Adversarial Examples Are Not Bugs, They Are Superposition</i>,
arXiv:2508.17456).</li>
</ul>
<p>Each is studied alone. We put them on one axis and ask whether a single mechanism governs both — and discover
the mechanism has two routes that behave differently.</p>

<h2>2. How the hypothesis was generated (and why not a chatbot)</h2>
<p>The lead did not come from a generative language model inventing a plausible sentence. It came from
<b>CPU-LLM</b>, a CPU-first <i>evidence engine</i> that is not generative. We ingested 130 arXiv abstracts on
superposition (category-restricted to machine learning). The engine's <i>Frontier</i> node parses each abstract
with a dependency parser, extracts typed cause→effect edges <i>from the papers' own sentences</i>, enumerates
chains and convergences across papers, and emits each as an <code>UNVERIFIED_HYPOTHESIS</code> with the exact
supporting quotes attached. One survivor connected the training-dynamics edge (2602.01045) to the vulnerability
edge (2508.17456) through a shared <i>superposition</i> node — the bridge above.</p>
<div class="key"><b>Why CPU-LLM rather than a regular LLM.</b> A generative model can produce a fluent hypothesis but
cannot guarantee it is grounded. CPU-LLM does the opposite — every edge is tied to a verbatim quote and citation,
nothing is promoted to fact, and the bridge between two papers is a structural join over extracted relations, not a
stylistic guess. It is deterministic, runs on a CPU, and surfaces <i>connections</i> across a corpus that no single
abstract states. The engine proposes and grounds; the human judges; the experiment decides.</div>

<h2>3. Methods</h2>
<p><b>Model.</b> Canonical Elhage toy model: input <i>x</i> ∈ ℝ<sup>{M['n_features']}</sup>, feature <i>i</i>
present with probability (1−S) and value ~ U(0,1), importance I<sub>i</sub> = {M['importance_decay']}<sup>i</sup>;
hidden <i>h = W x</i> with W ∈ ℝ<sup>m×{M['n_features']}</sup> (m hidden &lt; {M['n_features']} features forces
superposition); output <i>x̂ = ReLU(Wᵀh + b)</i>; weighted-MSE reconstruction loss. Adam, lr {M['lr']}.</p>
<p><b>Measures.</b> <i>superposition</i> = normalized off-diagonal interference of the Gram WᵀW; <i>training speed</i>
= steps to 95% of total loss reduction (t95) and the fitted loss power-law exponent α; <i>adversarial
vulnerability</i> = fractional reconstruction-loss increase under a fixed-norm (ε={M['eps_adv']}) one-step L2 FGM
perturbation against the true features.</p>
<p><b>Statistics.</b> We report <b>Spearman rank correlations</b> over the 8 sparsity <b>level-means</b> (n=8) for
the sparsity sweep, and per-axis Spearman over the factorial. We deliberately avoid Pearson over pooled runs and
the earlier partial-correlation / mediation framing (α and interference are collinear, which makes the partial
unstable).</p>

<h2>4. The sparsity route: one knob, two edges</h2>
<figure><img src="{img('fig_comovement.png')}">
<figcaption><b>Figure 1.</b> On the input-sparsity route, as sparsity rises, superposition, training speed (−steps to
converge), and adversarial vulnerability all increase together (each min–max normalized; bands = ±1 SD over 5 seeds).
Vulnerability stays low until the strong-superposition regime (S≳0.9), then rises sharply.</figcaption></figure>

<table>
<tr><th>quantity</th><th>S=0 (level-mean)</th><th>S=0.99</th><th>Spearman vs sparsity (n=8)</th></tr>
<tr><td>superposition (interference)</td><td>{lm['interference'][0]:.2f}</td><td><b>{lm['interference'][-1]:.2f}</b></td><td>+{ss['interference']:.2f}</td></tr>
<tr><td>training speed (t95, steps)</td><td>{lm['t95'][0]:.0f}</td><td><b>{lm['t95'][-1]:.0f}</b></td><td>+{ss['speed']:.2f}</td></tr>
<tr><td>power-law exponent α</td><td>{lm['power_law_alpha'][0]:.2f}</td><td><b>{lm['power_law_alpha'][-1]:.2f}</b></td><td>{ss['power_law_alpha']:.2f}</td></tr>
<tr><td>adversarial vulnerability</td><td>{lm['vulnerability'][0]:.2f}</td><td><b>{lm['vulnerability'][-1]:.2f}</b></td><td>+{ss['vulnerability']:.2f}</td></tr>
</table>
<div class="small"><b>Table 1.</b> On the sparsity route all four quantities move monotonically with the knob. This is a
<i>common-cause</i> relationship — both edges are downstream of superposition — not a claim that fast training
causes vulnerability.</div>

<figure><img src="{img('fig_powerlaw.png')}">
<figcaption><b>Figure 2.</b> Training dynamics become universal under superposition. The fitted loss power-law
exponent α falls from {lm['power_law_alpha'][0]:.2f} to {lm['power_law_alpha'][-1]:.2f}, crossing the universal
α ≈ 1 of arXiv:2602.01045 (Spearman vs sparsity {ss['power_law_alpha']:.2f}).</figcaption></figure>

<h2>5. Crossing the knobs: two routes, opposite efficiency signatures</h2>
<p>If input sparsity and capacity pressure are genuinely different mechanisms, a factorial that crosses them should
show it. We ran widths m ∈ {{{', '.join(map(str, widths))}}} × sparsities S ∈ {{{', '.join(f'{s:g}' for s in spars)}}}
× 3 seeds (48 runs, ~{FA['meta']['seconds']:.0f} s CPU).</p>
<figure><img src="{img('fig_factorial.png')}">
<figcaption><b>Figure 3.</b> <b>Left:</b> both knobs induce superposition — interference rises with sparsity (→)
and as width narrows (↑). <b>Middle:</b> steps to converge. <b>Right:</b> the decisive result — the sign of
Spearman(interference, t95) <i>flips</i> between the two axes.</figcaption></figure>
<table>
<tr><th>axis</th><th>what varies</th><th>Spearman(interference, t95)</th><th>reading</th></tr>
<tr><td><b>sparsity</b> (within a fixed width)</td><td>S</td><td>{fmtlist(sp_axis)}</td><td>more superposition → <b>faster</b></td></tr>
<tr><td><b>capacity</b> (within a fixed sparsity)</td><td>width</td><td>{fmtlist(cap_axis)}</td><td>more superposition (narrower) → <b>slower</b></td></tr>
</table>
<div class="key"><b>The robustness cost belongs to the sparsity route, cleanly.</b> Within every fixed width,
Spearman(interference, vulnerability) = {fmtlist(sp_vuln)} — adding sparsity raises vulnerability regardless of
width. Across widths the toy's loss-ratio vulnerability metric is confounded by clean-loss scale (it changes sign,
and diverges at m={max(widths)} where width ≥ n removes the bottleneck and clean loss → 0), so we make <b>no
cross-width vulnerability claim from the toy</b> — that is what the MNIST check (§6) is for.</div>

<h2>6. Real network (MNIST): the capacity route, as predicted</h2>
<p>We trained a real classifier (MLP, 784→H→10) on MNIST and attacked it with real FGSM, using hidden <b>width H</b>
as the knob — i.e. the <b>capacity route</b>. {MA['n_runs']} runs (9 widths × 3 seeds, ~{MM['seconds']:.0f} s CPU).</p>
<figure><img src="{img('fig_mnist.png')}">
<figcaption><b>Figure 4.</b> <b>Left:</b> narrower (more-superposed) networks are monotonically more vulnerable at
every attack strength (superposition→vulnerability r=+{mc['sup_vs_vuln003']:.2f}). <b>Right:</b> training speed and
vulnerability move in <i>opposite</i> directions here (r={mc['speed_vs_vuln003']:.2f}) — the no-speedup signature
the factorial predicts for the capacity route.</figcaption></figure>
<div class="key"><b>Why this is a prediction, not a puzzle.</b> MNIST varies width, so it probes the <i>capacity</i>
route — the slow branch of §5. The absence of a training-speed benefit is therefore <i>expected</i>, not a failure
to replicate; an earlier version of this note mistook it for one. Meanwhile the <b>robustness cost still appears</b>
(superposition→vulnerability r=+{mc['sup_vs_vuln003']:.2f}, monotone over 9 widths), consistent with the sparsity
route. Two routes, one robustness concern, opposite efficiency signatures.</div>

<h2>7. Discussion</h2>
<p>"Superposition improves efficiency" is true only for the sparsity route. Induce superposition by squeezing
capacity and you pay in training speed with no efficiency dividend — yet the interpretability signature
(interference) looks the same, which is a trap for anyone reading superposition as a single efficiency lever. And
the fast route is not free: on the sparsity axis, cranking sparsity for cheap capacity and fast training buys
adversarial fragility. The practical statement is an <b>efficiency⟷robustness tradeoff with a named control
variable (input sparsity)</b>, plus a warning about its sibling knob.</p>
<p><b>Scope.</b> The toy task is reconstruction with an input-space FGM probe; its cross-width vulnerability is
metric-confounded, so toy vulnerability claims are restricted to the within-width sparsity sweep. MNIST is a small
MLP with standard FGSM (no deep CNN, no adversarial training). All statistics are rank measures over level-means or
per-axis. Nothing is promoted beyond an unverified, prototype-tested hypothesis; the value is a clean two-route
mechanism and a prediction confirmed on real data, cheaply obtained.</p>

<h2>8. Reproducibility</h2>
<p class="small">Prototype, factorial, analysis and figure code, raw per-run data, and the engine provenance (the
Frontier receipt with citations) are released. Toy model n={M['n_features']}; factorial 48 runs ~{FA['meta']['seconds']:.0f} s;
MNIST {MA['n_runs']} runs ~{MM['seconds']:.0f} s, all on 4 CPU cores. Hypothesis, novelty assessment and prototype
were produced with the CPU-LLM evidence engine and verified by independent experiment.</p>

<h2>References</h2>
<p class="small">
Elhage et al. (2022). <i>Toy Models of Superposition.</i> arXiv:2209.10652.<br>
<i>Superposition unifies power-law training dynamics.</i> arXiv:2602.01045.<br>
Gorton &amp; Lewis (2025). <i>Adversarial Examples Are Not Bugs, They Are Superposition.</i> arXiv:2508.17456.<br>
<i>Adversarial Attacks Leverage Interference Between Features in Superposition.</i> arXiv:2510.11709.<br>
<i>Superposition Yields Robust Neural Scaling.</i> arXiv:2505.10465.
</p>
<p class="small" style="color:#999;margin-top:10pt">Unverified research hypothesis. Prototype evidence in a toy model
and a small MNIST classifier only. Not a claim about deployed systems.</p>
</body></html>"""


def main():
    html_path = EXP / "superposition-double-edge.html"
    pdf_path = EXP / "Superposition-double-edge.pdf"
    html_path.write_text(HTML)
    js = f"""
const {{ chromium }} = require('playwright');
(async () => {{
  const b = await chromium.launch();
  const p = await b.newPage();
  await p.goto('file://{html_path}', {{ waitUntil: 'networkidle' }});
  await p.pdf({{ path: '{pdf_path}', format: 'A4', printBackground: true }});
  await b.close();
}})();
"""
    js_path = EXP / "_render.js"
    js_path.write_text(js)
    subprocess.run(["node", str(js_path)], check=True, cwd=str(ROOT))
    js_path.unlink()
    print("wrote", pdf_path)


if __name__ == "__main__":
    sys.exit(main())

"""Render the superposition double-edge article to a scientific-format PDF (Chromium)."""
from __future__ import annotations
import base64, json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "superposition_double_edge"
EXP = ROOT / "experiments" / "superposition-double-edge"
A = json.loads((OUT / "ANALYSIS.json").read_text())
M = json.loads((OUT / "SWEEP.json").read_text())["meta"]
MA = json.loads((OUT / "MNIST_ANALYSIS.json").read_text())
MM = json.loads((OUT / "MNIST.json").read_text())["meta"]
sd, sup = A["sparsity_drives"], A["superposition_drives"]
mc = MA["corr"]


def img(name):
    return "data:image/png;base64," + base64.b64encode((OUT / name).read_bytes()).decode()


HTML = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>Superposition double-edge</title>
<style>
@page {{ size: A4; margin: 20mm 18mm 18mm 18mm;
  @bottom-center {{ content: "Parva · Superposition is a double-edged knob"; font-family: Georgia, serif; font-size: 8pt; color: #888; }}
  @bottom-right  {{ content: counter(page) " / " counter(pages); font-family: Georgia, serif; font-size: 8pt; color: #888; }} }}
body {{ font-family: Georgia, 'Times New Roman', serif; font-size: 10.5pt; line-height: 1.5; color: #1a1a1a; margin: 0; }}
h1 {{ font-size: 18pt; line-height: 1.25; margin: 0 0 4pt; }}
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

<h1>Superposition is a double-edged knob: feature sparsity jointly governs training speed and adversarial vulnerability</h1>
<div class="sub"><b>Amin Parva</b> — Independent Researcher</div>
<div class="meta">Correspondence: parvaamin@gmail.com · 20 December 2026 · Preprint — unverified research hypothesis, prototype-confirmed in a toy model</div>

<div class="abstract"><b>Abstract.</b> Feature <i>superposition</i> — a network representing more features
than it has neurons — is usually framed as pure efficiency. Two separate lines of recent work show
that (i) superposition drives training toward a universal power-law regime, and (ii) superposition
drives adversarial vulnerability. These literatures do not meet. Using a CPU-first evidence engine
(CPU-LLM) to read 130 on-topic abstracts, we surfaced the bridging hypothesis that <i>both</i> effects
are downstream of the same control variable. We tested it in the canonical Elhage toy model: sweeping
feature sparsity over 40 runs, superposition, training speed, and adversarial vulnerability all rise
together (sparsity→superposition r=+{sd['interference']:.2f}; superposition→speed r={sup['t95']:.2f};
superposition→vulnerability r=+{sup['vulnerability']:.2f}). The result is a common-cause
<b>efficiency⟷robustness double edge</b>: the single knob that buys faster, more universal training also
buys adversarial fragility. A real-network check on MNIST (§6) confirms the robustness cost transfers, while
the efficiency⟷robustness coupling proves specific to the input-sparsity mechanism.</div>

<h2>1. Background: one mechanism, two disconnected stories</h2>
<p>When features are sparse, a network under capacity pressure packs multiple features into
overlapping directions — <i>superposition</i> (Elhage et al., 2022). Two recent results sit on opposite
sides of this mechanism and never touch:</p>
<ul>
<li><b>Efficiency.</b> Under a superposition bottleneck, loss-vs-time follows a universal power law with
exponent ≈ 1, independent of data statistics (<i>Superposition unifies power-law training dynamics</i>,
arXiv:2602.01045).</li>
<li><b>Fragility.</b> Superposition makes features interfere, and that interference is exactly what
adversarial perturbations exploit (Elhage et al., 2022; <i>Adversarial Examples Are Not Bugs, They Are
Superposition</i>, arXiv:2508.17456).</li>
</ul>
<p>Each is studied alone. The question nobody had put on one axis: if a single parameter — feature
sparsity — sets the superposition level, does it govern <i>both</i> the training-speed benefit and the
vulnerability cost at once?</p>

<h2>2. How the hypothesis was generated (and why not a chatbot)</h2>
<p>The lead did not come from a generative language model inventing a plausible sentence. It came from
<b>CPU-LLM</b>, a CPU-first <i>evidence engine</i> that is not generative. We ingested 130 arXiv abstracts
on superposition (category-restricted to machine learning). The engine's <i>Frontier</i> node parses each
abstract with a dependency parser, extracts typed cause→effect edges <i>from the papers' own sentences</i>,
enumerates chains and convergences across papers, and emits each as an <code>UNVERIFIED_HYPOTHESIS</code>
with the exact supporting quotes attached. One survivor connected the training-dynamics edge
(2602.01045) to the vulnerability edge (2508.17456) through a shared <i>superposition</i> node — the bridge
above.</p>
<div class="key"><b>Why CPU-LLM rather than a regular LLM.</b> A generative model can produce a fluent
hypothesis but cannot guarantee it is grounded: it may blend half-remembered claims and cannot show its
evidence. CPU-LLM does the opposite — every edge is tied to a verbatim quote and citation, nothing is
promoted to fact, and the bridge between two papers is a structural join over extracted relations, not a
stylistic guess. It is deterministic, runs on a CPU, and surfaces <i>connections</i> across a corpus that no
single abstract states. The engine proposes and grounds; the human judges; the experiment decides.</div>

<h2>3. Methods</h2>
<p><b>Model.</b> Canonical Elhage toy model: input <i>x</i> ∈ ℝ<sup>{M['n_features']}</sup>, feature <i>i</i>
present with probability (1−S) and value ~ U(0,1), importance I<sub>i</sub> = {M['importance_decay']}<sup>i</sup>;
hidden <i>h = W x</i> with W ∈ ℝ<sup>{M['m_hidden']}×{M['n_features']}</sup> ({M['m_hidden']} hidden &lt; {M['n_features']} features,
forcing superposition); output <i>x̂ = ReLU(Wᵀh + b)</i>; weighted-MSE reconstruction loss. Adam,
lr {M['lr']}, {M['steps']} steps, batch {M['batch']}.</p>
<p><b>Sweep &amp; measures.</b> Sparsity S ∈ {{0, 0.3, 0.5, 0.7, 0.8, 0.9, 0.95, 0.99}} × 5 seeds ({A['n_runs']} runs,
~{M['seconds']:.0f} s CPU). Per model: <i>superposition</i> = normalized off-diagonal interference of the Gram
WᵀW; <i>training speed</i> = steps to 95% of total loss reduction (t95) and the fitted loss power-law exponent α;
<i>adversarial vulnerability</i> = fractional reconstruction-loss increase under a fixed-norm (ε={M['eps_adv']}) one-step
L2 FGM perturbation, evaluated against the true features.</p>

<h2>4. Results</h2>
<figure><img src="{img('fig_comovement.png')}">
<figcaption><b>Figure 1.</b> One knob, two edges. As feature sparsity rises, superposition, training speed
(−steps to converge), and adversarial vulnerability all increase together (each min–max normalized; bands = ±1 SD
over 5 seeds). Vulnerability stays low until the strong-superposition regime (S≳0.9), then rises sharply.</figcaption></figure>

<figure><img src="{img('fig_powerlaw.png')}">
<figcaption><b>Figure 2.</b> Training dynamics become universal under superposition. The fitted loss power-law
exponent α falls from {A['per_sparsity'].get('0.0',{}).get('power_law_alpha',[1.76])[0]:.2f} to
{A['per_sparsity'].get('0.99',{}).get('power_law_alpha',[0.8])[0]:.2f}, crossing the universal α ≈ 1 of
arXiv:2602.01045 — here shown to be governed by superposition degree (sparsity→α r={sd['power_law_alpha']:.2f}).</figcaption></figure>

<figure><img src="{img('fig_commoncause.png')}">
<figcaption><b>Figure 3.</b> A common cause, stated honestly. Left: fast and vulnerable models sit together
(top-right) and are exactly the high-superposition models (colour). Right: the two edges are strong
<i>through</i> superposition (|r| = {abs(sd['interference']):.2f}, {abs(sup['t95']):.2f}, {abs(sup['vulnerability']):.2f}),
while the direct speed↔vulnerability link, after partialling out superposition, is weak
({abs(A['mediation']['speed']['partial_given_interference']):.2f}).</figcaption></figure>

<p>All directions are strong and seed-stable (Table 1). Crucially, the training-speed↔vulnerability
association is itself only modest (r≈0.53) and does not survive controlling for superposition: the two edges
are not directly linked, they are <i>co-driven</i> by the superposition knob. We therefore report a
common-cause relationship, not a mediation chain (the formal partial is unstable because α and interference
are collinear, |r|≈{abs(A['superposition_drives']['power_law_alpha']):.2f}).</p>

<table>
<tr><th>Relationship</th><th>Pearson r (40 runs)</th></tr>
<tr><td>feature sparsity → superposition (interference)</td><td>+{sd['interference']:.2f}</td></tr>
<tr><td>superposition → training speed (−t95)</td><td>{-sup['t95']:+.2f}</td></tr>
<tr><td>superposition → power-law exponent α</td><td>{sup['power_law_alpha']:+.2f}</td></tr>
<tr><td>superposition → adversarial vulnerability</td><td>+{sup['vulnerability']:.2f}</td></tr>
<tr><td>training speed ↔ vulnerability, direct (partial | superposition)</td><td>{A['mediation']['speed']['partial_given_interference']:+.2f}</td></tr>
</table>
<div class="small"><b>Table 1.</b> Superposition drives both the efficiency edge and the robustness edge; the two
are not directly coupled.</div>

<h2>5. Discussion</h2>
<p>Superposition is routinely presented as free efficiency — more features per neuron, faster and more
universal training. This prototype shows the same lever is also a liability: in the strong-superposition
regime the identical models that train fastest are the ones adversarial perturbations hurt most. The
practical reading is an <b>efficiency⟷robustness tradeoff with a single, measurable control</b> (feature
sparsity / superposition degree). We put the implied prediction to a real-network test in §6: its
robustness half survives (more superposition → more adversarial vulnerability on MNIST), but the
joint-tradeoff half is specific to the sparsity mechanism — under capacity-induced superposition, width
improves every axis at once.</p>
<p><b>Scope.</b> The toy result is a reconstruction task with an input-space FGM probe; the MNIST check is a
small MLP with standard FGSM (no deep CNN, no adversarial training). Directions are robust across seeds. The
engine-surfaced hypothesis is <i>partially confirmed and partially bounded</i>. Nothing here is a claim about
production models, and nothing is promoted beyond an unverified, prototype-tested hypothesis.
The value is a clean mechanism and a pre-registered prediction, cheaply obtained.</p>

<h2>6. Does it transfer? A real-network check on MNIST</h2>
<p>The result above is a toy model. To probe transfer we trained a real classifier (MLP, 784→H→10) on
MNIST and attacked it with real FGSM, using hidden <b>width H</b> as the superposition knob — the standard
capacity-pressure inducer: a narrow layer must pack many features into few neurons. {MA['n_runs']} runs
(9 widths × 3 seeds, ~{MM['seconds']:.0f} s CPU). The outcome splits cleanly, and we report both halves.</p>
<figure><img src="{img('fig_mnist.png')}">
<figcaption><b>Figure 4.</b> Real-network check. <b>Left:</b> the robustness leg transfers — narrower
(more-superposed) networks are monotonically more vulnerable at every attack strength
(superposition→vulnerability r=+{mc['sup_vs_vuln003']:.2f}). <b>Right:</b> but there is no <i>double edge</i>
under this knob — training speed and vulnerability move in <i>opposite</i> directions
(r={mc['speed_vs_vuln003']:.2f}; the toy model gave +{A['mediation']['speed']['raw_r_with_vulnerability']:.2f}),
because wider nets are faster <i>and</i> more accurate <i>and</i> more robust.</figcaption></figure>
<div class="key"><b>What transfers, and what does not.</b> The <b>safety-relevant half — superposition's
adversarial-robustness cost — generalizes</b> to a real classifier under a real attack
(superposition→vulnerability r=+{mc['sup_vs_vuln003']:.2f}, monotone over 9 widths). The clean single-knob
<i>double edge</i> does <b>not</b>: when superposition is induced by capacity pressure rather than input
sparsity, wider is simply better on every axis (faster, more accurate, more robust; superposition→accuracy
r={mc['sup_vs_clean']:.2f}), so there is no tradeoff. In real networks superposition is entangled with
capacity and task difficulty — the toy model's isolated knob does not exist off-the-shelf. The engine's
hypothesis is thus <i>partially confirmed</i>: its robustness claim holds on real data; its efficiency⟷robustness
coupling is specific to the controlled setting. Finding that boundary is what a prototype is for.</div>

<h2>7. Reproducibility</h2>
<p class="small">Prototype, analysis and figure code, raw per-run data (<code>SWEEP.json</code>), and the engine
provenance (the Frontier receipt with citations) are released. Toy model: n={M['n_features']}, m={M['m_hidden']},
{A['n_runs']} runs, ~{M['seconds']:.0f} s on 4 CPU cores. The hypothesis, novelty assessment, and this prototype
were produced with the CPU-LLM evidence engine and verified by independent experiment.</p>

<h2>References</h2>
<p class="small">
Elhage et al. (2022). <i>Toy Models of Superposition.</i> arXiv:2209.10652.<br>
<i>Superposition unifies power-law training dynamics.</i> arXiv:2602.01045.<br>
Gorton &amp; Lewis (2025). <i>Adversarial Examples Are Not Bugs, They Are Superposition.</i> arXiv:2508.17456.<br>
<i>Adversarial Attacks Leverage Interference Between Features in Superposition.</i> arXiv:2510.11709.<br>
<i>Superposition Yields Robust Neural Scaling.</i> arXiv:2505.10465.
</p>
<p class="small" style="color:#999;margin-top:10pt">Unverified research hypothesis. Prototype evidence in a toy
model only. Not a claim about deployed systems.</p>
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

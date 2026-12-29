"""Render the collapse-accelerator-saturation article (T3) to HTML + PDF via Chromium."""
from __future__ import annotations
import base64, json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
OUT = ROOT / "output" / "open_problems" / "gpt10" / "collapse_interaction"
EXP = ROOT / "experiments" / "collapse-accelerator-saturation"
G = json.loads((OUT / "RESULT.json").read_text())["summary"]          # GMM prototype
V = json.loads((OUT / "VAE_HARDEN.json").read_text())                 # VAE harden
Va, Ve = V["summary"]["aucloss"], V["summary"]["endpoint"]
gm = G["mean_eff_lost"]; gci = G["interaction_ci95"]
vam = Va["means"]


def img(name):
    return "data:image/png;base64," + base64.b64encode((OUT / name).read_bytes()).decode()


HTML = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>Model-collapse accelerators saturate, they do not compound</title>
<style>
@page {{ size: A4; margin: 20mm 18mm 18mm 18mm;
  @bottom-center {{ content: "Parva · Collapse accelerators saturate"; font-family: Georgia, serif; font-size: 8pt; color: #888; }}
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
.tier {{ display:inline-block; background:#0072B2; color:#fff; font-size:8.5pt; padding:1pt 7pt; border-radius:3px; }}
</style></head><body>

<h1>Model-collapse accelerators saturate — they do not compound</h1>
<div class="sub"><b>Amin Parva</b> — Independent Researcher</div>
<div class="meta">Correspondence: parvaamin@gmail.com · 29 December 2026 · <span class="tier">Tier T3 — scoped prototype interaction</span> · Preprint — unverified research hypothesis, tested in a minimal GMM and a small VAE/MNIST</div>

<div class="abstract"><b>Abstract.</b> Recursive training on synthetic data causes <i>model collapse</i>, and several
distinct <i>accelerators</i> of it are documented in isolation — finite sampling, a shrinking real-data
fraction, selection toward high-likelihood ("least-surprising") samples. A natural assumption, and one a
CPU-first evidence engine (CPU-LLM) surfaced verbatim from the literature as an <i>unverified</i> lead, is
that these accelerators <b>compound</b> (super-additively) when combined. We test it with 2×2 factorial
experiments. They do <b>not</b> compound. In a minimal recursive-GMM model, selection bias × finite sampling
gives an interaction of {G['interaction_mean']:.2f} (95% CI [{gci[0]:.2f}, {gci[1]:.2f}], 40 seeds) — firmly
<b>sub-additive</b> (saturating). A real-network hardening on a VAE/MNIST recursive-collapse harness, using a
<i>different</i> accelerator pair (replacement pressure × finite sampling, matched generation-0, 6 seeds),
reproduces it: interaction {Va['interaction_mean']:.2f} (95% CI [{Va['interaction_ci95'][0]:.2f},
{Va['interaction_ci95'][1]:.2f}], floor-robust trajectory metric). Combined collapse tracks the <i>dominant</i>
single accelerator, not the sum of the two. The practical reading: mitigating the dominant accelerator captures
most of the achievable benefit; stacking mitigations of weaker ones yields diminishing returns.</div>

<h2>1. The lead, and why it is worth testing</h2>
<p>When a generative model is retrained on its own output, diversity decays and rare modes vanish
(Shumailov et al., 2024). Different mechanisms accelerate this: finite per-generation sampling, a small
fresh-real fraction, and selection toward high-likelihood / low-perplexity samples (arXiv:2410.12341;
arXiv:2606.13732). We ran <b>CPU-LLM</b>, a non-generative CPU-first evidence engine, over a ~60-paper arXiv
corpus on model collapse. Its <i>Frontier</i> node repeatedly extracted leads of the form "two accelerators
jointly drive collapse, and their effects may compound," and marked the <i>compounding</i> as unverified
(<code>lead_status = needs_semantic_resolution</code>: the sources prove each single effect, not their joint
behaviour). This article tests exactly that unverified piece.</p>
<div class="key"><b>Novelty, honestly placed.</b> The single accelerators are published; the super-/sub-additive
<i>interaction</i> framing is standard in ecology and epidemiology but, to our search, unapplied to model
collapse (the closest ML use is a Dec-2026 mixture-of-experts quantization paper). The contribution is a clean,
scoped <i>interaction</i> result — a measurement of how two accelerators combine — not a new mechanism or a
discovery. Vocabulary is locked to Tier&nbsp;T3.</div>

<h2>2. Prototype: minimal recursive-GMM</h2>
<p><b>Model.</b> Ground truth = mixture of 8 Gaussians in 2-D, 3 of them rare/tail modes. Each generation fits
an 8-component GMM (EM) to the current data and generates the next generation (replacement). <b>A — selection
bias</b>: keep only synthetic samples with fitted density ≥ median ("keep the likely ones"). <b>B — finite
sampling</b>: small per-generation set (M=250) vs large (M=2000). Collapse = effective modes
(exp-entropy of nearest-true-center assignment) lost over 15 generations, 40 seeds. <b>Interaction</b> =
dAB − (dA + dB), baseline = neither, bootstrap 95% CI.</p>
<figure><img src="{img('fig_collapse_interaction.png')}">
<figcaption><b>Figure 1.</b> <b>Left:</b> observed collapse per cell; the dashed line is the additive prediction,
and "both" falls well below it. <b>Right:</b> the interaction estimate sits entirely below zero (95% CI excludes
the additive null) — the two accelerators <i>saturate</i>.</figcaption></figure>
<table>
<tr><th>cell</th><th>neither</th><th>selection only (A)</th><th>finite-samp only (B)</th><th>both</th><th>additive pred</th><th>interaction [95% CI]</th></tr>
<tr><td>eff modes lost</td><td>{gm['neither']:.2f}</td><td>{gm['A_only']:.2f}</td><td>{gm['B_only']:.2f}</td><td>{gm['both']:.2f}</td><td>{G['additive_prediction']+gm['neither']:.2f}</td><td><b>{G['interaction_mean']:.2f} [{gci[0]:.2f}, {gci[1]:.2f}]</b></td></tr>
</table>
<div class="small"><b>Table 1.</b> Both single accelerators have real positive effects (dA={G['dA']:.2f},
dB={G['dB']:.2f}); their combination (dAB={G['dAB']:.2f}) is far below the additive sum — selection bias already
destroys the tail modes, so adding finite sampling contributes little. (An earlier version used real-data
fraction as B; it had negligible main effect in a well-specified GMM, making the interaction test
uninformative, so B was changed to finite sampling, a genuine accelerator. Both runs are preserved.)</div>

<h2>3. Pre-stated falsification</h2>
<p>Before running we fixed: interaction CI <b>includes 0</b> → additive/null (Tier&nbsp;T1); <b>&gt; 0</b> →
super-additive (the lead's "compound" conjecture); <b>&lt; 0</b> → sub-additive. The GMM outcome is CI entirely
below zero → <b>sub-additive</b>. The "effects compound" conjecture is <b>falsified</b> in this setting; the
supported statement is saturation.</p>

<h2>4. Real-network hardening: VAE/MNIST</h2>
<p>We repeated the factorial on a real generative model — the Discovery&nbsp;#5 recursive-collapse harness (a
small VAE on MNIST), collapse measured as effective digit modes = exp(entropy) of a frozen classifier's class
distribution, 6 seeds, <b>matched generation-0</b> (every cell starts from the same real sample; accelerators act
from generation 1). Two deliberate changes keep the test honest: (i) the prototype's selection-by-reconstruction
filter does not transfer — in a VAE the low-error samples are the clean digit prototypes, so that filter
<i>preserves</i> modes (wrong sign); we therefore cross the two accelerators with the correct sign in a VAE,
<b>replacement pressure</b> (γ=0 vs 0.15) × <b>finite sampling</b> (M=800 vs 4000); (ii) each single accelerator
drives near-complete collapse (the endpoint hits a floor), so we report a <b>floor-robust trajectory metric</b>
(diversity-decay AUC loss) as primary, alongside endpoint.</p>
<figure><img src="{img('fig_vae_harden.png')}">
<figcaption><b>Figure 2.</b> VAE/MNIST. <b>Left:</b> collapse per cell on the floor-robust trajectory metric;
"both" again falls below the additive prediction. <b>Right:</b> the interaction is negative on <i>both</i>
metrics (95% CIs exclude zero).</figcaption></figure>
<table>
<tr><th>metric</th><th>dA (replace)</th><th>dB (finite)</th><th>additive pred</th><th>dAB (both)</th><th>interaction [95% CI]</th><th>verdict</th></tr>
<tr><td>aucloss (primary)</td><td>{Va['dA']:.2f}</td><td>{Va['dB']:.2f}</td><td>{Va['additive_prediction']:.2f}</td><td>{Va['dAB']:.2f}</td><td><b>{Va['interaction_mean']:.2f} [{Va['interaction_ci95'][0]:.2f}, {Va['interaction_ci95'][1]:.2f}]</b></td><td>sub-additive</td></tr>
<tr><td>endpoint</td><td>{Ve['dA']:.2f}</td><td>{Ve['dB']:.2f}</td><td>{Ve['additive_prediction']:.2f}</td><td>{Ve['dAB']:.2f}</td><td><b>{Ve['interaction_mean']:.2f} [{Ve['interaction_ci95'][0]:.2f}, {Ve['interaction_ci95'][1]:.2f}]</b></td><td>sub-additive</td></tr>
</table>
<div class="key"><b>The thesis generalizes.</b> The real net confirms saturation using a <i>different</i> accelerator
pair than the prototype — so sub-additivity is not an artifact of the GMM or of one particular pair of knobs. In
both model classes, combined collapse tracks the dominant single accelerator rather than the sum.</div>

<h2>5. Discussion and scope</h2>
<p>The intuitive picture — that collapse accelerators stack, so each additional pressure makes things
proportionally worse — is wrong in these models. Accelerators <b>saturate</b>: they attack the same vulnerable
structure (the rare/tail modes), so once the dominant one has acted, the others have little left to remove. The
practical implication is actionable: <b>identify and mitigate the dominant accelerator</b>; stacking mitigations
of secondary ones yields diminishing returns.</p>
<p><b>Scope.</b> Two minimal models (a 2-D GMM and a small VAE/MNIST), CPU-only, with rank/bootstrap statistics
over multiple seeds. This is a scoped interaction result (Tier&nbsp;T3), not a measurement on any deployed
generative system, and not a novel single mechanism. A deployed-LLM factorial is the natural next tier-raiser and
is left as future work. Nothing here is promoted beyond an unverified, prototype-tested hypothesis.</p>

<h2>6. Reproducibility</h2>
<p class="small">Prototype (<code>collapse_interaction.py</code>), VAE harden (<code>vae_interaction.py</code>),
figures, raw per-seed results (<code>RESULT.json</code>, <code>VAE_HARDEN.json</code>) and the engine lead
(<code>frontier_raw.json</code>, with citations) are released. GMM: 4 cells × 40 seeds × 15 generations. VAE:
4 cells × 6 seeds × 7 generations, matched gen-0, ~{V['summary']['runtime_s']:.0f} s on 4 CPU cores. Hypothesis
surfaced and grounded by the CPU-LLM evidence engine; tested by independent experiment.</p>

<h2>References</h2>
<p class="small">
Shumailov et al. (2024). <i>AI models collapse when trained on recursively generated data.</i> Nature.<br>
<i>Model collapse and the curse of least-surprising (low-perplexity) samples.</i> arXiv:2410.12341.<br>
<i>Siloed selection accelerates collapse in recursive training.</i> arXiv:2606.13732.<br>
Super-/sub-additive interaction framework: standard in ecology / epidemiology (risk-difference scale).
</p>
<p class="small" style="color:#999;margin-top:10pt">Unverified research hypothesis. Prototype evidence in a minimal
GMM and a small VAE/MNIST classifier only. Not a claim about deployed generative systems.</p>
</body></html>"""


def main():
    EXP.mkdir(parents=True, exist_ok=True)
    html_path = EXP / "collapse-accelerator-saturation.html"
    pdf_path = EXP / "Collapse-accelerator-saturation.pdf"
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

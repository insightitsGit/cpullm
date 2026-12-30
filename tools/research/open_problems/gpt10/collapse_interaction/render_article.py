"""Render the collapse-accelerator-saturation article (T3, revised per review) to HTML + PDF."""
from __future__ import annotations
import base64, json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
OUT = ROOT / "output" / "open_problems" / "gpt10" / "collapse_interaction"
EXP = ROOT / "experiments" / "collapse-accelerator-saturation"
G = json.loads((OUT / "RESULT.json").read_text())["summary"]          # GMM prototype
R = json.loads((OUT / "ROBUSTNESS.json").read_text())                 # robustness battery
V = json.loads((OUT / "VAE_HARDEN.json").read_text())                 # VAE harden
VM = json.loads((OUT / "VAE_MULTICONFIG.json").read_text())           # VAE multi-config robustness
Va, Ve = V["summary"]["aucloss"], V["summary"]["endpoint"]
gm = G["mean_eff_lost"]; gci = G["interaction_ci95"]
surf = R["dose_response_surface"]; mm = R["multi_metric"]["metrics"]
jt = R["rare_mode_overlap"]["mean_jaccard_tail_modes"]
ja = R["rare_mode_overlap"]["mean_jaccard_all_modes"]


def img(name):
    return "data:image/png;base64," + base64.b64encode((OUT / name).read_bytes()).decode()


def ci(d):
    return f"{d['interaction']:+.2f} [{d['ci95'][0]:.2f}, {d['ci95'][1]:.2f}]"


HTML = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>Sub-additive interactions between model-collapse accelerators</title>
<style>
@page {{ size: A4; margin: 20mm 18mm 18mm 18mm;
  @bottom-center {{ content: "Parva · Sub-additive interactions between collapse accelerators"; font-family: Georgia, serif; font-size: 8pt; color: #888; }}
  @bottom-right  {{ content: counter(page) " / " counter(pages); font-family: Georgia, serif; font-size: 8pt; color: #888; }} }}
body {{ font-family: Georgia, 'Times New Roman', serif; font-size: 10.5pt; line-height: 1.5; color: #1a1a1a; margin: 0; }}
h1 {{ font-size: 16pt; line-height: 1.25; margin: 0 0 4pt; }}
h2 {{ font-size: 12pt; margin: 15pt 0 5pt; border-bottom: 1px solid #ddd; padding-bottom: 2pt; }}
.sub {{ color: #444; font-size: 10pt; margin: 2pt 0 1pt; }}
.meta {{ color: #666; font-size: 9pt; margin-bottom: 10pt; }}
.abstract {{ background: #f6f7f9; border-left: 3px solid #0072B2; padding: 9pt 12pt; font-size: 10pt; margin: 10pt 0; }}
figure {{ margin: 12pt 0; text-align: center; page-break-inside: avoid; }}
figure img {{ max-width: 100%; border: 1px solid #eee; }}
figcaption {{ font-size: 8.8pt; color: #555; margin-top: 4pt; text-align: left; }}
table {{ border-collapse: collapse; width: 100%; font-size: 9.1pt; margin: 8pt 0; }}
th, td {{ border: 1px solid #ddd; padding: 3pt 7pt; text-align: left; }}
th {{ background: #f0f2f4; }}
code {{ background: #f0f2f4; padding: 0 3px; border-radius: 3px; font-size: 9pt; }}
.small {{ font-size: 8.8pt; color: #555; }}
a {{ color: #0072B2; text-decoration: none; }}
.key {{ background:#fff8f933; border-left:3px solid #D55E00; padding:7pt 11pt; margin:9pt 0; font-size:10pt; }}
.tier {{ display:inline-block; background:#0072B2; color:#fff; font-size:8.5pt; padding:1pt 7pt; border-radius:3px; }}
ul {{ margin: 5pt 0; }}
</style></head><body>

<h1>Sub-additive interactions between model-collapse accelerators in recursive generative models</h1>
<div class="sub"><b>Amin Parva</b> — Independent Researcher</div>
<div class="meta">Correspondence: parvaamin@gmail.com · 29 December 2026 · <span class="tier">Tier T3 — scoped prototype interaction</span> · Preprint — unverified research hypothesis, tested in a minimal GMM and a small VAE/MNIST</div>

<div class="abstract"><b>Abstract.</b> Several drivers of generative <i>model collapse</i> are documented in
isolation — finite sampling, replacement pressure (low real-data fraction), and selection toward
high-likelihood ("least-surprising") samples. Combined pressures are often described as <i>amplifying</i> or
<i>compounding</i> collapse. We test that directly with 2×2 factorials and a dose-response grid, after a
CPU-first evidence engine (CPU-LLM) surfaced the "compound" assumption as an <i>unverified</i> lead. When two
accelerators both act <b>strongly</b>, their combination is <b>sub-additive</b> (they <i>saturate</i>): in a
minimal recursive-GMM, I = dAB−(dA+dB) = {G['interaction_mean']:.2f} (95% CI [{gci[0]:.2f}, {gci[1]:.2f}],
40 seeds); a VAE/MNIST hardening with a <i>different</i> pair (replacement × finite sampling, matched
generation-0, 6 seeds) agrees, {Va['interaction_mean']:.2f} (95% CI [{Va['interaction_ci95'][0]:.2f},
{Va['interaction_ci95'][1]:.2f}]). The effect is <b>dose-dependent</b> — only {surf['n_subadditive']}/{surf['n_total']}
grid cells reach significance, those where both accelerators act strongly — and holds on three aggregate
diversity metrics though not on a direct rare-mode count. The practical reading, as a hypothesis: the dominant
accelerator dominates; mitigating it captures most of the benefit, while stacking mitigations of weaker ones
yields diminishing returns.</div>

<h2>1. The lead, and three novelty claims kept separate</h2>
<p>When a generative model is retrained on its own output, diversity decays and rare modes vanish
(Shumailov et al., 2024). We ran <b>CPU-LLM</b>, a non-generative CPU-first evidence engine, over a ~60-paper
arXiv corpus on model collapse. Its <i>Frontier</i> node repeatedly extracted leads of the form "two
accelerators jointly drive collapse, and their effects may compound," marking the compounding as unverified
(<code>lead_status = needs_semantic_resolution</code>). This note tests that piece, and keeps three claims
distinct and honestly ranked:</p>
<ul>
<li><b>(strong) the interaction measurement</b> — a controlled factorial of whether two accelerators combine
super- or sub-additively; to our search, not previously reported;</li>
<li><b>(weaker) the saturation reading</b> — that they saturate because they attack the same tail structure;
our data are <i>consistent with</i> this but do not establish it;</li>
<li><b>(weakest) the mitigation recommendation</b> — "fix the dominant accelerator first," a hypothesis that
follows only if saturation generalizes.</li>
</ul>

<h2>2. Prototype: minimal recursive-GMM</h2>
<p><b>Model.</b> Ground truth = mixture of 8 Gaussians in 2-D, 3 rare/tail modes. Each generation fits an
8-component GMM (EM) and generates the next (replacement). <b>A — selection bias</b>: keep only synthetic
samples with fitted density ≥ a quantile ("keep the likely ones"). <b>B — finite sampling</b>: small
per-generation set (M=250) vs large (2000). Collapse = effective modes (exp-entropy of nearest-true-center
assignment) lost over 15 generations, 40 seeds. <b>Interaction</b> I = dAB − (dA + dB), baseline = neither,
computed per seed, bootstrap 95% CI.</p>
<figure><img src="{img('fig_collapse_interaction.png')}">
<figcaption><b>Figure 1.</b> <b>Left:</b> collapse per cell; "both" falls below the additive prediction (dashed).
<b>Right:</b> the interaction sits entirely below zero (CI excludes the additive null).</figcaption></figure>
<table>
<tr><th>cell</th><th>neither</th><th>selection (A)</th><th>finite-samp (B)</th><th>both</th><th>additive pred</th><th>interaction [95% CI]</th></tr>
<tr><td>eff modes lost</td><td>{gm['neither']:.2f}</td><td>{gm['A_only']:.2f}</td><td>{gm['B_only']:.2f}</td><td>{gm['both']:.2f}</td><td>{G['additive_prediction']+gm['neither']:.2f}</td><td><b>{G['interaction_mean']:.2f} [{gci[0]:.2f}, {gci[1]:.2f}]</b></td></tr>
</table>
<div class="small"><b>Table 1.</b> Both single effects real (dA={G['dA']:.2f}, dB={G['dB']:.2f}); combined
(dAB={G['dAB']:.2f}) is well below the additive sum. (An earlier version used real-data fraction as B; it had
negligible main effect in a well-specified GMM, so B was changed to finite sampling. Both runs preserved.)</div>

<h2>3. Robustness: the effect is real but dose-dependent</h2>
<p>We varied both accelerator strengths across a grid (selection keep-fraction ∈ {{0.75, 0.5, 0.25}} × sample
size ∈ {{1000, 500, 250}}, 12 seeds) and recomputed the 2×2 interaction at every dose pair.</p>
<figure><img src="{img('fig_robustness.png')}">
<figcaption><b>Figure 2.</b> <b>Left:</b> interaction surface over the dose grid; only the strong-dose cells (★,
95% CI&lt;0) are significantly sub-additive. <b>Right:</b> at the strong dose the interaction is sub-additive on
three aggregate diversity metrics but additive on the direct rare-mode count; tail-mode overlap between the two
accelerators (acting alone) is Jaccard {jt:.2f}.</figcaption></figure>
<ul>
<li><b>Dose-dependence.</b> {surf['n_subadditive']}/{surf['n_total']} grid cells reach significance, those where
both accelerators act strongly (keep≤0.5, M=250). At larger M the finite-sampling main effect is small, so no
interaction is resolvable — uninformative, not additive. Sub-additivity holds <i>where both accelerators
meaningfully act</i>; it is not universal across strengths.</li>
<li><b>Metric-robustness.</b> At the strong dose (24 seeds): effective modes {ci(mm['eff'])}, modes-covered
{ci(mm['cov'])}, entropy {ci(mm['ent'])} — all sub-additive; the direct <b>rare-mode count is additive</b>
({ci(mm['tail'])}).</li>
<li><b>Mechanism probe.</b> Alone, selection and finite sampling lose largely the <i>same</i> tail modes
(tail-mode Jaccard {jt:.2f}; all-modes {ja:.2f}). This is <b>consistent with</b> their attacking the same
vulnerable structure — but, given the additive tail-count interaction, we do <b>not</b> assert that mechanism.</li>
</ul>
<div class="key"><b>Pre-stated falsification.</b> CI including 0 → additive; &gt;0 → super-additive (the lead's
conjecture); &lt;0 → sub-additive. At strong doses the CI is entirely below zero → the "compound" conjecture is
falsified there; the effect weakens and becomes unresolvable as either accelerator weakens.</div>

<h2>4. Real-network hardening: VAE/MNIST</h2>
<p>We repeated the factorial on the Discovery&nbsp;#5 recursive-collapse harness (a small VAE on MNIST),
collapse = effective digit modes = exp(entropy) of a frozen classifier's class distribution, 6 seeds,
<b>matched generation-0</b> (every cell starts from the same real sample; accelerators act from generation 1).
Two changes keep signs honest: (i) selection-by-reconstruction does not transfer to a VAE (low-error samples
are the clean prototypes, so that filter <i>preserves</i> modes), so we cross the two accelerators with correct
sign in a VAE — <b>replacement pressure</b> (γ=0 vs 0.15) × <b>finite sampling</b> (M=800 vs 4000), a different
pair; (ii) each single accelerator nearly fully collapses the VAE (endpoint floor), so the primary metric is a
<b>floor-robust trajectory</b> AUC loss.</p>
<p class="small"><b>Statistics.</b> Seeds are paired across all four cells (identical gen-0 sample per seed); the
interaction is computed per seed; the bootstrap (5000 draws) resamples those per-seed interaction values.</p>
<figure><img src="{img('fig_vae_harden.png')}">
<figcaption><b>Figure 3.</b> VAE/MNIST. The interaction is negative on both metrics (95% CIs exclude zero). These
cells are in the strong-dose regime, exactly where the GMM grid shows sub-additivity.</figcaption></figure>
<table>
<tr><th>metric</th><th>dA (replace)</th><th>dB (finite)</th><th>additive pred</th><th>dAB (both)</th><th>interaction [95% CI]</th></tr>
<tr><td>aucloss (primary)</td><td>{Va['dA']:.2f}</td><td>{Va['dB']:.2f}</td><td>{Va['additive_prediction']:.2f}</td><td>{Va['dAB']:.2f}</td><td><b>{Va['interaction_mean']:.2f} [{Va['interaction_ci95'][0]:.2f}, {Va['interaction_ci95'][1]:.2f}]</b></td></tr>
<tr><td>endpoint</td><td>{Ve['dA']:.2f}</td><td>{Ve['dB']:.2f}</td><td>{Ve['additive_prediction']:.2f}</td><td>{Ve['dAB']:.2f}</td><td><b>{Ve['interaction_mean']:.2f} [{Ve['interaction_ci95'][0]:.2f}, {Ve['interaction_ci95'][1]:.2f}]</b></td></tr>
</table>
<div class="key"><b>What this does and does not show.</b> A different accelerator pair in a different model class
gives the same strong-dose verdict — supporting generality of the <i>strong-dose</i> sub-additivity. It is one
small VAE configuration with 6 seeds; it is not broad evidence about generative models generally, and says
nothing about weak-dose regimes.</div>

<h3 style="font-size:11pt;margin:12pt 0 4pt">4a. VAE robustness across capacity and seeds (reviewer response)</h3>
<p>To test whether the VAE verdict depends on one architecture or seed set, we re-ran the full factorial at
<b>three capacities</b> — small (hidden&nbsp;200, latent&nbsp;10), base (400/20), large (400/40) — with
<b>{VM['n_seeds']} seeds each</b> ({VM['n_seeds']}&nbsp;seeds × 3&nbsp;configs × 4&nbsp;cells = {VM['n_seeds']*12}
recursive-collapse runs).</p>
<figure><img src="{img('fig_vae_multiconfig.png')}">
<figcaption><b>Figure 4.</b> The interaction stays <b>sub-additive in every capacity</b> on both metrics; all
95% CIs exclude zero. Magnitude shrinks with capacity (large VAE has more head-room before saturation), but the
sign is stable.</figcaption></figure>
<table>
<tr><th>config</th><th>interaction (aucloss) [95% CI]</th><th>interaction (endpoint) [95% CI]</th><th>verdict</th></tr>
{''.join(f"<tr><td>{c} (H{VM['configs'][c]['H']} Z{VM['configs'][c]['Z']})</td>"
         f"<td>{VM['configs'][c]['aucloss']['interaction_mean']:.2f} "
         f"[{VM['configs'][c]['aucloss']['interaction_ci95'][0]:.2f}, {VM['configs'][c]['aucloss']['interaction_ci95'][1]:.2f}]</td>"
         f"<td>{VM['configs'][c]['endpoint']['interaction_mean']:.2f} "
         f"[{VM['configs'][c]['endpoint']['interaction_ci95'][0]:.2f}, {VM['configs'][c]['endpoint']['interaction_ci95'][1]:.2f}]</td>"
         f"<td>sub-additive</td></tr>" for c in VM['configs'])}
</table>
<div class="key">The strong-dose sub-additive verdict is <b>robust to VAE capacity and to {VM['n_seeds']} seeds</b>,
not an artifact of one configuration. It remains one model class (VAE/MNIST) and one accelerator pair, in the
strong-dose regime.</div>

<h2>5. Scope and limitations</h2>
<p><b>Tier T3.</b> Two minimal models (2-D GMM, small VAE/MNIST), CPU-only, rank/bootstrap statistics over
multiple seeds. Not a T0 discovery: the single accelerators are published, and the super-/sub-additive framing
is standard in ecology/epidemiology. Demonstrated for <b>two accelerator pairs</b> (not all pairings), in the
<b>strong-dose</b> regime, on aggregate diversity metrics. The saturation mechanism is <i>consistent with</i>
the data, not established. VAE robustness across capacity and seeds is now shown (§4a); a deployed-LLM factorial
and a VAE dose-response remain the natural tier-raisers and future work. Nothing here is promoted beyond an
unverified hypothesis.</p>

<h2>6. Related work</h2>
<p class="small">
Shumailov et al. (2024). <i>AI models collapse when trained on recursively generated data.</i> Nature — recursive
collapse in GMMs and VAEs; loss of distributional tails.<br>
<i>When Sample Selection Bias Precipitates Model Collapse.</i> arXiv:2606.13732 — biased selection dominates and
added synthetic volume fails to counteract it (consistent with our "dominant accelerator" reading; that sub-claim
is therefore not novel).<br>
<i>ForTIFAI: Fending Off Recursive Training Induced Failure.</i> arXiv:2509.08972 / Nature s44387 — collapse
"amplified by approximation errors and finite sampling"; the loose compounding language our factorial refines.<br>
<i>A Probabilistic Perspective on Model Collapse.</i> arXiv:2505.13947 — biased estimation accelerates collapse.<br>
<i>Rate of Model Collapse in Recursive Training.</i> arXiv:2412.17646.<br>
<i>Predicting Rare-Mode Collapse in Recursive Generative Training.</i> arXiv:2611.30897.<br>
To our search, none reports a controlled factorial measuring the super-/sub-additive <i>interaction</i> of two
accelerators — the contribution here.
</p>

<h2>7. Reproducibility</h2>
<p class="small">Code (<code>collapse_interaction.py</code>, <code>collapse_robustness.py</code>,
<code>vae_interaction.py</code>, <code>vae_multiconfig.py</code>), raw per-seed data (<code>RESULT.json</code>,
<code>ROBUSTNESS.json</code>, <code>VAE_HARDEN.json</code>, <code>VAE_MULTICONFIG.json</code>), figures, and the
engine lead (with citations) are released. GMM base 40 seeds; robustness grid 12 seeds/cell, multi-metric 24
seeds; VAE 4 cells × 6 seeds (matched gen-0, ~{V['summary']['runtime_s']:.0f} s); VAE multi-config 3 capacities
× {VM['n_seeds']} seeds × 4 cells (~{VM['summary_runtime_s']:.0f} s) on 4 CPU cores. Hypothesis surfaced and grounded by the CPU-LLM evidence
engine; tested by independent experiment.</p>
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
